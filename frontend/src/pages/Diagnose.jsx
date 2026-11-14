import { useEffect, useState } from "react";
import { useNavigate } from "react-router-dom";
import { api } from "../api";
import { useAuth } from "../auth";
import { ErrorBox } from "../components/Bits";

export default function Diagnose() {
  const { user } = useAuth();
  const nav = useNavigate();
  const [file, setFile] = useState(null);
  const [preview, setPreview] = useState(null);
  const [error, setError] = useState("");
  const [busy, setBusy] = useState(false);

  useEffect(() => () => preview && URL.revokeObjectURL(preview), [preview]);

  const pick = (e) => {
    const f = e.target.files?.[0];
    setError("");
    if (!f) return;
    if (!f.type.startsWith("image/")) return setError("Please choose a photo (JPG or PNG).");
    if (f.size > 8 * 1024 * 1024) return setError("Photo is too large (max 8 MB).");
    setFile(f);
    setPreview(URL.createObjectURL(f));
  };

  const submit = async () => {
    if (!file) return setError("Choose or take a photo first.");
    setBusy(true);
    setError("");
    try {
      const form = new FormData();
      form.append("file", file);
      const d = await api("/api/diagnoses", { method: "POST", form });
      nav(`/diagnosis/${d.id}`);
    } catch (err) {
      setError(err.message);
      setBusy(false);
    }
  };

  return (
    <div>
      <h1>Hello, {user.name.split(" ")[0]}</h1>
      <p className="muted">Take a clear photo of <b>one tomato leaf</b> in daylight, filling most of the frame.</p>
      <div className="card">
        <label className="dropzone">
          {preview ? <img src={preview} alt="Selected leaf" /> : <span>📷 Tap to take or choose a photo</span>}
          <input type="file" accept="image/*" capture="environment" onChange={pick} hidden />
        </label>
        <ErrorBox error={error} />
        <button className="btn primary wide" onClick={submit} disabled={busy || !file}>
          {busy ? <span className="spinner">Checking the leaf…</span> : "Diagnose"}
        </button>
          {busy ? "Checking the leaf…" : "Diagnose"}
        </button>
      </div>
      <div className="card how">
        <h3>How it works</h3>
        <ol>
          <li><b>Three AI models</b> (ConvNeXt, EfficientNet, ResNet) look at your photo.</li>
          <li>If they <b>agree and are confident</b>, you get advice right away.</li>
          <li>If they <b>disagree</b>, you are asked 1–3 simple yes/no questions chosen from trusted farming guides.</li>
          <li>If the leaf looks like <b>nothing they know</b>, your case goes to an agriculture expert.</li>
          <li>All advice comes from trusted documents, puts eco-friendly steps first, and is checked for banned pesticides.</li>
        </ol>
      </div>
    </div>
  );
}
