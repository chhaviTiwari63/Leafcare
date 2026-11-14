import { useState } from "react";
import { api } from "../api";
import { useAuth } from "../auth";
import { ErrorBox } from "../components/Bits";

export default function Settings() {
  const { user, setUser, health } = useAuth();
  const [name, setName] = useState(user.name);
  const [language, setLanguage] = useState(user.language);
  const [msg, setMsg] = useState("");
  const [error, setError] = useState("");

  const save = async (e) => {
    e.preventDefault();
    setMsg(""); setError("");
    if (!name.trim()) return setError("Name cannot be empty.");
    try {
      setUser(await api("/api/auth/me", { method: "PATCH", body: { name, language } }));
      setMsg("Saved.");
    } catch (err) { setError(err.message); }
  };

  return (
    <div className="card narrow">
      <h1>Settings</h1>
      <form className="form" onSubmit={save}>
        <label>Name<input value={name} onChange={(e) => setName(e.target.value)} /></label>
        <label>Language for questions and advice
          <select value={language} onChange={(e) => setLanguage(e.target.value)}>
            {Object.entries(health?.languages || { en: "English" }).map(([k, v]) => <option key={k} value={k}>{v}</option>)}
          </select>
        </label>
        {!health?.llm && language !== "en" && (
          <p className="small muted">Translation needs the language model (GROQ_API_KEY on the server). Until then, text stays in English.</p>
        )}
        <ErrorBox error={error} />
        <button className="btn primary">Save</button> <span className="small">{msg}</span>
      </form>
      <p className="small muted">Account: {user.email} · role: {user.role}</p>
    </div>
  );
}
