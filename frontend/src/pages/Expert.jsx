import { useEffect, useState } from "react";
import { api, imageUrl } from "../api";
import { ErrorBox, PipelineTrace, ProbBars } from "../components/Bits";

function CaseCard({ d, classes, onDone }) {
  const [disease, setDisease] = useState("");
  const [reply, setReply] = useState(d.expert_reply || "");
  const [error, setError] = useState("");
  const [busy, setBusy] = useState(false);

  const submit = async (e) => {
    e.preventDefault();
    if (!disease) return setError("Choose the disease (or 'Other').");
    if (reply.trim().length < 5) return setError("Write a short answer for the farmer.");
    setBusy(true);
    setError("");
    try {
      await api(`/api/expert/${d.id}/reply`, { method: "POST", body: { disease, reply } });
      onDone();
    } catch (err) {
      setError(err.message);
      setBusy(false);
    }
  };

  return (
    <div className="card">
      <div className="grid2">
        <div>
          <img className="leaf" src={imageUrl(d.image_url)} alt="Farmer's leaf" />
          <p className="small muted">From {d.farmer?.name} · {new Date(d.created_at).toLocaleString()}</p>
        </div>
        <div>
          <ProbBars items={d.top} title="System's final estimate" />
          <PipelineTrace d={d} />
          {d.questions.length > 0 && (
            <ul className="small">
              {d.questions.map((q, i) => <li key={i}>{q.question} — <b>{q.answer}</b></li>)}
            </ul>
          )}
        </div>
      </div>
      <form className="form" onSubmit={submit}>
        <label>Your diagnosis (saved as a label for future training)
          <select value={disease} onChange={(e) => setDisease(e.target.value)}>
            <option value="">Choose…</option>
            {classes.map((c) => <option key={c.label} value={c.label}>{c.name}</option>)}
            <option value="other">Other / not a disease in the list</option>
          </select>
        </label>
        <label>Answer for the farmer
          <textarea rows={4} value={reply} onChange={(e) => setReply(e.target.value)} placeholder="What is it and what should the farmer do?" />
        </label>
        <ErrorBox error={error} />
        <button className="btn primary" disabled={busy}>{busy ? "Sending…" : "Send answer"}</button>
      </form>
    </div>
  );
}

export default function Expert() {
  const [tab, setTab] = useState("open");
  const [rows, setRows] = useState(null);
  const [classes, setClasses] = useState([]);
  const [error, setError] = useState("");

  const load = () => {
    setRows(null);
    api(`/api/expert/queue?status=${tab}`).then(setRows).catch((e) => setError(e.message));
  };
  useEffect(load, [tab]);
  useEffect(() => { api("/api/meta/classes").then(setClasses).catch(() => {}); }, []);

  return (
    <div>
      <h1>Expert queue</h1>
      <p className="muted">Cases where the system said "I don't know". Your answer goes to the farmer, and your label can be used to retrain the models.</p>
      <div className="tabs">
        <button className={tab === "open" ? "active" : ""} onClick={() => setTab("open")}>Waiting</button>
        <button className={tab === "done" ? "active" : ""} onClick={() => setTab("done")}>Answered</button>
      </div>
      <ErrorBox error={error} />
      {!rows ? <p className="muted">Loading…</p> : rows.length === 0 ? <p className="muted">No cases here.</p> :
        rows.map((d) => tab === "open"
          ? <CaseCard key={d.id} d={d} classes={classes} onDone={load} />
          : (
            <div key={d.id} className="card list-item static">
              <img src={imageUrl(d.image_url)} alt="" />
              <div><b>{d.expert_disease}</b><div className="small">{d.expert_reply}</div></div>
            </div>
          ))}
    </div>
  );
}
