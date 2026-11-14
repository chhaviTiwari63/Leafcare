"""Step 1-2 of the pipeline: three CNNs + ensemble + calibration.

Real mode  : loads convnext_tiny.pt, efficientnet_b0.pt, resnet50.pt and router.json
             (all produced by the Colab research code) from backend/outputs/.
Demo mode  : used automatically when those files are missing, so you can build and test
             the app before training finishes. Predictions are FAKE and the UI says so.
"""
import hashlib
import json
import os

import numpy as np

from . import config
from .core import ensemble, softmax


class Detector:
    demo = False

    def __init__(self):
        import timm
        import torch
        from torchvision import transforms as T

        self.torch = torch
        r = json.load(open(config.ROUTER_FILE))
        self.classes, self.thresholds, self.temps = r["classes"], r["thresholds"], r["temperatures"]
        self.device = torch.device("cuda" if torch.cuda.is_available() else "cpu")
        self.tf = T.Compose([T.Resize((config.IMG_SIZE, config.IMG_SIZE)), T.ToTensor(),
                             T.Normalize((0.485, 0.456, 0.406), (0.229, 0.224, 0.225))])
        self.models = {}
        for m in config.MODELS:
            net = timm.create_model(m, pretrained=False, num_classes=len(self.classes))
            net.load_state_dict(torch.load(os.path.join(config.MODELS_DIR, f"{m}.pt"), map_location=self.device))
            self.models[m] = net.eval().to(self.device)

    def predict(self, image_path, heatmap_path=None):
        from PIL import Image
        img = Image.open(image_path).convert("RGB")
        x = self.tf(img).unsqueeze(0).to(self.device)
        per_model = []
        with self.torch.no_grad():
            for m, net in self.models.items():
                per_model.append(softmax(net(x).cpu().numpy(), self.temps[m]))
        mean, agree = ensemble(per_model)
        if heatmap_path:
            self._grad_cam(img, x, int(mean[0].argmax()), heatmap_path)
        return {
            "probs": mean[0], "agree": float(agree[0]),
            "per_model": {m: int(p[0].argmax()) for m, p in zip(self.models, per_model)},
        }

    def _grad_cam(self, img, x, target, out_path):
        try:
            from PIL import Image
            from pytorch_grad_cam import GradCAM
            from pytorch_grad_cam.utils.image import show_cam_on_image
            from pytorch_grad_cam.utils.model_targets import ClassifierOutputTarget
        except ImportError:
            return
        name, net = next(iter(self.models.items()))
        layer = net.stages[-1] if "convnext" in name else (net.conv_head if "efficientnet" in name else list(net.children())[-3])
        with GradCAM(model=net, target_layers=[layer]) as cam:
            heat = cam(input_tensor=x, targets=[ClassifierOutputTarget(target)])[0]
        rgb = np.asarray(img.resize((config.IMG_SIZE, config.IMG_SIZE)), dtype=np.float32) / 255
        Image.fromarray(show_cam_on_image(rgb, heat, use_rgb=True)).save(out_path)


class DemoDetector:
    """Fake, repeatable predictions from the image bytes. For building the app only."""
    demo = True

    def __init__(self):
        self.classes = config.DEMO_CLASSES
        self.thresholds = config.DEFAULT_THRESHOLDS
        self.models = {m: None for m in config.MODELS}

    def predict(self, image_path, heatmap_path=None):
        seed = int(hashlib.sha256(open(image_path, "rb").read()).hexdigest()[:8], 16)
        rng = np.random.default_rng(seed)
        k = len(self.classes)
        kind = seed % 3                                   # spread demo cases over the 3 roads
        per_model = []
        main, second = rng.choice(k, 2, replace=False)
        for _ in self.models:
            logits = rng.normal(0, 0.5, k)
            if kind == 0:
                logits[main] += 6                         # all agree, confident  -> sure
            elif kind == 1:
                logits[main] += 3
                logits[second] += 2.7 + rng.normal(0, 0.6)  # two diseases compete -> unsure
            per_model.append(softmax(logits[None, :]))    # kind 2: flat         -> unknown
        mean, agree = ensemble(per_model)
        return {"probs": mean[0], "agree": float(agree[0]),
                "per_model": {m: int(p[0].argmax()) for m, p in zip(self.models, per_model)}}


_DETECTOR = None


def get_detector():
    global _DETECTOR
    if _DETECTOR is None:
        files = [os.path.join(config.MODELS_DIR, f"{m}.pt") for m in config.MODELS] + [config.ROUTER_FILE]
        if all(os.path.exists(f) for f in files):
            _DETECTOR = Detector()
        else:
            missing = [os.path.basename(f) for f in files if not os.path.exists(f)]
            print(f"[detector] DEMO MODE: missing {missing} in {config.OUTPUTS_DIR}")
            _DETECTOR = DemoDetector()
    return _DETECTOR
