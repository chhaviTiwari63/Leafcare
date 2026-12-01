import { useState } from "react";
import { useAuth } from "../auth";
import { ErrorBox } from "../components/Bits";

const ROADS = [
  { cls: "sure", name: "Sure", text: "All three models agree. You get advice straight away." },
  { cls: "unsure", name: "Unsure", text: "The models disagree. You answer 1–3 yes/no questions first." },
  { cls: "unknown", name: "Unknown", text: "Nothing it knows. Your photo goes to an agriculture expert." },
];

export default function Login() {
  const { login, register, health } = useAuth();
  const [mode, setMode] = useState("login");
  const [f, setF] = useState({ name: "", email: "", password: "", language: "en" });
  const [error, setError] = useState("");
  const [busy, setBusy] = useState(false);
  const set = (k) => (e) => setF({ ...f, [k]: e.target.value });

  const submit = async (e) => {
    e.preventDefault();
    setError("");
    if (mode === "register" && !f.name.trim()) return setError("Please enter your name.");
    if (f.password.length < 6) return setError("Password must be at least 6 characters.");
    setBusy(true);
    try {
      mode === "login" ? await login(f.email, f.password) : await register(f.name, f.email, f.password, f.language);
    } catch (err) {
      setError(err.message);
    } finally {
      setBusy(false);
    }
  };

  return (
    <div className="auth-split">
      <section className="auth-aside">
        <h1 className="display">A leaf doctor that knows when it isn’t sure.</h1>
        <p>Photograph one tomato leaf. LeafCare checks it with three AI models, then takes one of three roads:</p>
        <ul className="roads">
          {ROADS.map((r) => (
            <li key={r.cls} className={`road road-${r.cls}`}>
              <b>{r.name}</b>
              <span>{r.text}</span>
            </li>
          ))}
        </ul>
        <p className="aside-note">Advice comes only from trusted farming guides, eco-friendly steps first, with banned pesticides removed.</p>
      </section>

      <section className="card auth-card">
        <h2>{mode === "login" ? "Log in" : "Create your account"}</h2>
        <form onSubmit={submit} className="form">
          {mode === "register" && (
            <label>Name<input value={f.name} onChange={set("name")} autoComplete="name" /></label>
          )}
          <label>Email<input type="email" required value={f.email} onChange={set("email")} autoComplete="email" /></label>
          <label>Password<input type="password" required value={f.password} onChange={set("password")}
            autoComplete={mode === "login" ? "current-password" : "new-password"} /></label>
          {mode === "register" && health?.languages && (
            <label>Language for advice
              <select value={f.language} onChange={set("language")}>
                {Object.entries(health.languages).map(([k, v]) => <option key={k} value={k}>{v}</option>)}
              </select>
            </label>
          )}
          <ErrorBox error={error} />
          <button className="btn primary wide" disabled={busy}>
            {busy ? <><span className="spinner" aria-hidden="true" /> Please wait…</> : mode === "login" ? "Log in" : "Sign up"}
          </button>
        </form>
        <p className="small center switch">
          {mode === "login" ? "New here? " : "Already have an account? "}
          <button className="link" onClick={() => { setMode(mode === "login" ? "register" : "login"); setError(""); }}>
            {mode === "login" ? "Create an account" : "Log in"}
          </button>
        </p>
      </section>
    </div>
  );
}
