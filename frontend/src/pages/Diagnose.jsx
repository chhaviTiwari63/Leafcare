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
      <div className="page-head">
        <h1 className="display">Hello, {user.name.split(" ")[0]}</h1>
        <p className="muted">Take a clear photo of <b>one tomato leaf</b> in daylight, filling most of the frame.</p>
      </div>

      <div className="diagnose-grid">
        <div className="card capture">
          <label className={`dropzone viewfinder ${preview ? "has-photo" : ""} ${busy ? "disabled" : ""}`}>
            <i className="corner tl" /><i className="corner tr" /><i className="corner bl" /><i className="corner br" />
            {preview ? <img src={preview} alt="Selected leaf" /> : (
              <span className="dz-empty">
                <svg width="44" height="44" viewBox="0 0 24 24" aria-hidden="true" fill="none" stroke="currentColor" strokeWidth="1.6" strokeLinecap="round" strokeLinejoin="round">
                  <path d="M4 8h3l2-3h6l2 3h3v11H4z" /><circle cx="12" cy="13" r="3.5" />
                </svg>
                <b>Take or choose a photo</b>
                <span className="small">JPG or PNG, up to 8 MB</span>
              </span>
            )}
            {busy && <span className="scanline" aria-hidden="true" />}
            <input type="file" accept="image/*" capture="environment" onChange={pick} hidden disabled={busy} />
          </label>
          {preview && !busy && <p className="small muted center">Tap the photo to choose a different one.</p>}
          <ErrorBox error={error} />
          <button className="btn primary wide big" onClick={submit} disabled={busy || !file} aria-busy={busy}>
            {busy ? <><span className="spinner" aria-hidden="true" /> Checking the leaf…</> : "Diagnose this leaf"}
          </button>
        </div>

        <div className="card how">
          <h3>What happens next</h3>
          <ol className="steps">
            <li><b>Three AI models</b> (ConvNeXt, EfficientNet, ResNet) look at your photo.</li>
            <li>If they <b>agree and are confident</b>, you get advice right away.</li>
            <li>If they <b>disagree</b>, you answer 1–3 simple yes/no questions chosen from trusted farming guides.</li>
            <li>If the leaf looks like <b>nothing they know</b>, your case goes to an agriculture expert.</li>
            <li>All advice comes from trusted documents, puts eco-friendly steps first, and is checked for banned pesticides.</li>
          </ol>
        </div>
      </div>
    </div>
  );
}
