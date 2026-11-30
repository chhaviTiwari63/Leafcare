import { useEffect, useState } from "react";
import { Link, useParams } from "react-router-dom";
import { api, imageUrl } from "../api";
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

  const feedback = async (f) => {
    try {
      await api(`/api/diagnoses/${id}/feedback`, { method: "POST", body: { feedback: f } });
      setD({ ...d, feedback: f });
    } catch (e) {
      setError(e.message);
    }
  };

  if (error && !d) return <ErrorBox error={error} />;
  if (!d) return <p className="muted center">Loading…</p>;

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
              <div className="btn-row">
                <button className="btn primary" disabled={busy} onClick={() => answer("yes")}>{busy ? <span className="spinner">Checking the leaf…</span> : "Yes"}</button>
                <button className="btn" disabled={busy} onClick={() => answer("no")}>{busy ? <span className="spinner">Checking the leaf…</span> : "No"}</button>
                <button className="btn ghost" disabled={busy} onClick={() => answer("not sure")}>{busy ? <span className="spinner">Checking the leaf…</span> : "Not sure"}</button>
              </div>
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
  <>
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
    {/* Download report button */}
    {['answered','abstained','expert_answered'].includes(d.status) && (
      <button className="btn primary" onClick={async () => {
        try {
          const resp = await fetch(`/api/diagnoses/${id}/report`, { headers: { Authorization: `Bearer ${localStorage.getItem('leafcare_token') || ''}` } });
          if (!resp.ok) throw new Error(await resp.text());
          const blob = await resp.blob();
          const url = window.URL.createObjectURL(blob);
          const a = document.createElement('a');
          a.href = url;
          const disposition = resp.headers.get('content-disposition');
          const filename = disposition && disposition.includes('filename=') ? disposition.split('filename=')[1] : `leafcare_report_${id}.pdf`;
          a.download = filename;
          document.body.appendChild(a);
          a.click();
          a.remove();
          window.URL.revokeObjectURL(url);
        } catch (e) {
          setError(e.message);
        }
      }}>Download report</button>
    )}
  </>
)}

              try {
                const resp = await fetch(`/api/diagnoses/${id}/report`, { headers: { Authorization: `Bearer ${localStorage.getItem('leafcare_token') || ''}` } });
                if (!resp.ok) throw new Error(await resp.text());
                const blob = await resp.blob();
                const url = window.URL.createObjectURL(blob);
                const a = document.createElement('a');
                a.href = url;
                const disposition = resp.headers.get('content-disposition');
                const filename = disposition && disposition.includes('filename=') ? disposition.split('filename=')[1] : `leafcare_report_${id}.pdf`;
                a.download = filename;
                document.body.appendChild(a);
                a.click();
                a.remove();
                window.URL.revokeObjectURL(url);
              } catch (e) {
                setError(e.message);
              }
            }}>Download report</button>
          )}
        </>
      )}
        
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
