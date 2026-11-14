import { useState } from "react";
import { useAuth } from "../auth";
import { ErrorBox } from "../components/Bits";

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
    <div className="auth-wrap">
      <div className="card">
        <h1>{mode === "login" ? "Welcome back" : "Create your account"}</h1>
        <p className="muted">Photograph a tomato leaf and get safe, trusted advice. When the system is not sure, it asks you a question or sends your case to an expert.</p>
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
          <button className="btn primary" disabled={busy}>{busy ? "Please wait…" : mode === "login" ? "Log in" : "Sign up"}</button>
        </form>
        <p className="small center">
          {mode === "login" ? "New here? " : "Already have an account? "}
          <button className="link" onClick={() => { setMode(mode === "login" ? "register" : "login"); setError(""); }}>
            {mode === "login" ? "Create an account" : "Log in"}
          </button>
        </p>
      </div>
    </div>
  );
}
