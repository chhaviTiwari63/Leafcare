import { useEffect, useState } from "react";
import { api, getToken } from "../api";
import { useAuth } from "../auth";
import { ErrorBox } from "../components/Bits";

function ExportLabels() {
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState("");

  const download = async () => {
    setBusy(true);
    setError("");
    try {
      const base = import.meta.env.VITE_API_URL || "";
      const res = await fetch(`${base}/api/admin/export-labels`, {
        headers: { Authorization: `Bearer ${getToken() || ""}` },
      });
      if (!res.ok) throw new Error(`Export failed (error ${res.status}).`);
      const url = URL.createObjectURL(await res.blob());
      const a = document.createElement("a");
      a.href = url;
      a.download = "leafcare_expert_labels.zip";
      document.body.appendChild(a);
      a.click();
      a.remove();
      setTimeout(() => URL.revokeObjectURL(url), 1000);
    } catch (e) {
      setError(e.message === "Failed to fetch" ? "Cannot reach the server. Check your internet and try again." : e.message);
    } finally {
      setBusy(false);
    }
  };

  return (
    <div className="card">
      <h3>Expert labels for retraining</h3>
      <p className="small muted">Download every case an expert has answered: photos sorted into one folder per disease, plus labels.csv. Add them to the training data to improve the models.</p>
      <button className="btn primary" onClick={download} disabled={busy}>
        {busy ? "Preparing zip…" : "Export expert labels (zip)"}
      </button>
      <ErrorBox error={error} />
    </div>
  );
}

function Stats() {
  const [s, setS] = useState(null);
  const [error, setError] = useState("");
  useEffect(() => { api("/api/admin/stats").then(setS).catch((e) => setError(e.message)); }, []);
  if (error) return <ErrorBox error={error} />;
  if (!s) return <p className="muted">Loading…</p>;
  const max = Math.max(1, ...s.timeline.map((t) => t.count));
  const road = (k) => s.by_road[k] || 0;
  const pct = (n) => (s.total ? Math.round((100 * n) / s.total) : 0);
  return (
    <>
      <div className="stats">
        <div className="stat"><b>{s.total}</b><span>diagnoses</span></div>
        <div className="stat"><b>{pct(road("sure"))}%</b><span>sure</span></div>
        <div className="stat"><b>{pct(road("unsure"))}%</b><span>asked questions</span></div>
        <div className="stat"><b>{pct(road("unknown"))}%</b><span>said "I don't know"</span></div>
        <div className="stat"><b>{s.avg_questions_when_unsure}</b><span>avg questions when unsure</span></div>
        <div className="stat"><b>{s.open_expert_cases}</b><span>open expert cases</span></div>
      </div>
      <div className="card">
        <h3>Diagnoses per day (last 14 days)</h3>
        <div className="bars">
          {s.timeline.map((t) => (
            <div key={t.day} className="bar-col" title={`${t.day}: ${t.count}`}>
              <div className="bar" style={{ height: `${(100 * t.count) / max}%` }} />
              <span>{t.day.slice(8)}</span>
            </div>
          ))}
        </div>
      </div>
      <div className="card">
        <h3>Most common diseases</h3>
        {Object.keys(s.by_disease).length === 0 ? <p className="muted small">None yet.</p> : (
          <table className="table"><tbody>
            {Object.entries(s.by_disease).map(([k, v]) => <tr key={k}><td>{k}</td><td>{v}</td></tr>)}
          </tbody></table>
        )}
        <p className="small muted">Feedback: 👍 {s.feedback.helpful || 0} · 👎 {s.feedback.not_helpful || 0} · Users: {s.users}</p>
      </div>
    </>
  );
}

function Docs() {
  const [docs, setDocs] = useState([]);
  const [error, setError] = useState("");
  const [busy, setBusy] = useState(false);
  const load = () => api("/api/admin/docs").then(setDocs).catch((e) => setError(e.message));
  useEffect(() => { load(); }, []);

  const upload = async (e) => {
    const f = e.target.files?.[0];
    e.target.value = "";
    if (!f) return;
    setBusy(true);
    setError("");
    try {
      const form = new FormData();
      form.append("file", f);
      await api("/api/admin/docs", { method: "POST", form });
      await load();
    } catch (err) {
      setError(err.message);
    } finally {
      setBusy(false);
    }
  };
  const remove = async (file) => {
    if (!confirm(`Delete ${file} from the knowledge base?`)) return;
    try { await api(`/api/admin/docs/${encodeURIComponent(file)}`, { method: "DELETE" }); load(); }
    catch (err) { setError(err.message); }
  };

  return (
    <div className="card">
      <h3>Knowledge base (RAG documents)</h3>
      <p className="small muted">Trusted tomato guides used for questions and advice. Uploading or deleting re-builds the search index automatically. Use real sources (state agricultural university, ICAR, TNAU).</p>
      <label className="btn">{busy ? "Uploading…" : "Upload .md, .txt or .pdf"}
        <input type="file" accept=".md,.txt,.pdf" hidden onChange={upload} disabled={busy} />
      </label>
      <ErrorBox error={error} />
      <table className="table"><tbody>
        {docs.map((d) => (
          <tr key={d.file}><td>{d.title}<div className="small muted">{d.file}</div></td>
            <td><button className="btn small" onClick={() => remove(d.file)}>Delete</button></td></tr>
        ))}
      </tbody></table>
    </div>
  );
}

function Banned() {
  const [text, setText] = useState("");
  const [msg, setMsg] = useState("");
  useEffect(() => { api("/api/admin/banned").then((r) => setText(r.text)).catch((e) => setMsg(e.message)); }, []);
  const save = async () => {
    try { await api("/api/admin/banned", { method: "PUT", body: { text } }); setMsg("Saved."); }
    catch (e) { setMsg(e.message); }
  };
  return (
    <div className="card">
      <h3>Banned pesticides (checker agent)</h3>
      <p className="small muted">One name per line. Lines starting with # are ignored. Paste the official list (India: CIB&amp;RC).</p>
      <textarea rows={6} value={text} onChange={(e) => { setText(e.target.value); setMsg(""); }} />
      <button className="btn primary" onClick={save}>Save</button> <span className="small">{msg}</span>
    </div>
  );
}

function Users() {
  const { user } = useAuth();
  const [rows, setRows] = useState([]);
  const [error, setError] = useState("");
  useEffect(() => { api("/api/admin/users").then(setRows).catch((e) => setError(e.message)); }, []);
  const setRole = async (id, role) => {
    try {
      const u = await api(`/api/admin/users/${id}/role`, { method: "PATCH", body: { role } });
      setRows(rows.map((r) => (r.id === id ? u : r)));
    } catch (e) { setError(e.message); }
  };
  return (
    <div className="card">
      <h3>Users</h3>
      <ErrorBox error={error} />
      <table className="table"><tbody>
        {rows.map((r) => (
          <tr key={r.id}><td>{r.name}<div className="small muted">{r.email}</div></td>
            <td>
              <select value={r.role} disabled={r.id === user.id} onChange={(e) => setRole(r.id, e.target.value)}>
                <option value="farmer">farmer</option><option value="expert">expert</option><option value="admin">admin</option>
              </select>
            </td></tr>
        ))}
      </tbody></table>
    </div>
  );
}

export default function Admin() {
  const [tab, setTab] = useState("stats");
  return (
    <div>
      <h1>Admin</h1>
      <div className="tabs">
        {[["stats", "Dashboard"], ["docs", "Knowledge base"], ["banned", "Banned list"], ["users", "Users"]].map(([k, v]) => (
          <button key={k} className={tab === k ? "active" : ""} onClick={() => setTab(k)}>{v}</button>
        ))}
      </div>
      {tab === "stats" && <><Stats /><ExportLabels /></>}
      {tab === "docs" && <Docs />}
      {tab === "banned" && <Banned />}
      {tab === "users" && <Users />}
    </div>
  );
}
