import { useEffect, useState } from "react";
import { Link, useParams } from "react-router-dom";
import { api, getToken, imageUrl } from "../api";
import { Badge, ErrorBox, PipelineTrace, ProbBars, STATUS_INFO } from "../components/Bits";

export default function Result() {
  const { id } = useParams();
  const [d, setD] = useState(null);
  const [error, setError] = useState("");
  const [busy, setBusy] = useState(false);
  const [showHeat, setShowHeat] = useState(false);

  useEffect(() => {
    api(`/api/diagnoses/${id}`).then(setD).catch((e) => setError(e.message));
  }, [id]);

  const answer = async (a) => {
    setBusy(true);
    setError("");
    try {
      setD(await api(`/api/diagnoses/${id}/answer`, { method: "POST", body: { answer: a } }));
    } catch (e) {
      setError(e.message);
    } finally {
      setBusy(false);
    }
  };

  const [downloading, setDownloading] = useState(false);

  const downloadReport = async () => {
    setDownloading(true);
    setError("");
    try {
      const base = import.meta.env.VITE_API_URL || "";
      const res = await fetch(`${base}/api/diagnoses/${id}/report`, {
        headers: { Authorization: `Bearer ${getToken() || ""}` },
      });
      if (!res.ok) throw new Error(`Could not create the report (error ${res.status}).`);
      const blob = await res.blob();
      const url = URL.createObjectURL(blob);
      const a = document.createElement("a");
      a.href = url;
      a.download = `leafcare_report_${id}.pdf`;
      document.body.appendChild(a);
      a.click();
      a.remove();
      setTimeout(() => URL.revokeObjectURL(url), 1000);
    } catch (e) {
      setError(e.message === "Failed to fetch" ? "Cannot reach the server. Check your internet and try again." : e.message);
    } finally {
      setDownloading(false);
    }
  };

  const feedback = async (f) => {
    try {
      await api(`/api/diagnoses/${id}/feedback`, { method: "POST", body: { feedback: f } });
      setD({ ...d, feedback: f });
    } catch (e) {
      setError(e.message);
    }
  };

  if (error && !d) return <ErrorBox error={error} />;
  if (!d) return <p className="checking center"><span className="spinner dark" aria-hidden="true" /> Loading…</p>;

  return (
    <div>
      <p><Link to="/history">← History</Link></p>
      {d.demo && <div className="demo-banner inline">This result was made in demo mode: the prediction is fake.</div>}
      <div className="result-head">
        <h1>{d.disease ? d.disease : d.status === "asking" ? "A few quick questions" : "Not sure"}</h1>
        <Badge info={STATUS_INFO[d.status]} />
      </div>

      <div className="grid2">
        <div className="card">
          <img className="leaf" src={imageUrl(showHeat && d.heatmap_url ? d.heatmap_url : d.image_url)} alt="Leaf photo" />
          {d.heatmap_url && (
            <button className="btn small" onClick={() => setShowHeat(!showHeat)}>
              {showHeat ? "Show photo" : "Show where the model looked"}
            </button>
          )}
        </div>
        <div className="card">
          {d.status === "asking" && d.question && (
            <div className="question">
              <div className="small muted">Question {d.question.number} of up to {d.question.max}</div>
              <h2>{d.question.text}</h2>
              <div className="btn-row answer-row">
                <button className="btn primary big" disabled={busy} onClick={() => answer("yes")}>Yes</button>
                <button className="btn big" disabled={busy} onClick={() => answer("no")}>No</button>
                <button className="btn ghost big" disabled={busy} onClick={() => answer("not sure")}>Not sure</button>
              </div>
              {busy && <p className="checking"><span className="spinner dark" aria-hidden="true" /> Checking your answer…</p>}
              <p className="small muted">This question was chosen from trusted guides because it best separates the possible diseases below.</p>
            </div>
          )}
          <ProbBars items={d.top} title={d.questions.length ? "Current estimate (after your answers)" : "Current estimate"} />
          {d.questions.length > 0 && <ProbBars items={d.start_top} title="Before your answers" />}
          {d.confidence != null && <p className="small">Confidence: <b>{Math.round(d.confidence * 100)}%</b></p>}
        </div>
      </div>

      <ErrorBox error={error} />

      {d.advice && d.status !== "asking" && (
        <div className={`card ${d.status === "answered" ? "advice" : "abstain"}`}>
          <h3>{d.status === "answered" ? "What to do" : "We could not identify this leaf"}</h3>
          <div className="pre">{d.advice}</div>
          {d.sources.length > 0 && <p className="small muted">Sources: {d.sources.join(", ")}</p>}
          {d.check && d.status === "answered" && (
            <p className="small muted">
              Safety check: {d.check.banned?.length ? `removed banned pesticide(s): ${d.check.banned.join(", ")}` : "no banned pesticides"}
              {d.check.grounding_checked ? " · every sentence checked against the sources" : ""}
            </p>
          )}
        </div>
      )}

      {d.expert_reply && (
        <div className="card expert-reply">
          <h3>Expert's answer{d.expert_disease ? `: ${d.expert_disease}` : ""}</h3>
          <div className="pre">{d.expert_reply}</div>
        </div>
      )}

      {["answered", "expert_answered"].includes(d.status) && (
        <div className="card">
          <span className="small">Was this helpful? </span>
          <button className={`btn small ${d.feedback === "helpful" ? "primary" : ""}`} onClick={() => feedback("helpful")}>👍 Yes</button>{" "}
          <button className={`btn small ${d.feedback === "not_helpful" ? "primary" : ""}`} onClick={() => feedback("not_helpful")}>👎 No</button>
        </div>
      )}

      {["answered", "abstained", "expert_answered"].includes(d.status) && (
        <div className="card">
          <button className="btn primary" onClick={downloadReport} disabled={downloading}>
            {downloading ? <><span className="spinner" aria-hidden="true" /> Preparing report…</> : "Download report (PDF)"}
          </button>
        </div>
      )}

      <details className="card">
        <summary>How the system decided</summary>
        <PipelineTrace d={d} />
        {d.questions.length > 0 && (
          <>
            <h4>4 · Questions asked (answers update the probabilities with Bayes' rule)</h4>
            <ul>
              {d.questions.map((q, i) => (
                <li key={i} className="small">{q.question} — <b>{q.answer}</b> <span className="muted">(information gain {q.info_gain} bits)</span></li>
              ))}
            </ul>
          </>
        )}
      </details>
    </div>
  );
}
