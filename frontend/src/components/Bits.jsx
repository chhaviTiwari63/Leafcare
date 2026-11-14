export const ROAD_INFO = {
  sure: { label: "Sure", cls: "badge-sure", text: "All three models agree and are confident." },
  unsure: { label: "Unsure", cls: "badge-unsure", text: "The models disagree, so the system asks you questions." },
  unknown: { label: "Unknown", cls: "badge-unknown", text: "Confidence is very low: the system does not guess." },
};

export const STATUS_INFO = {
  asking: { label: "Waiting for your answer", cls: "badge-unsure" },
  answered: { label: "Diagnosis ready", cls: "badge-sure" },
  abstained: { label: "Sent to an expert", cls: "badge-unknown" },
  expert_answered: { label: "Expert replied", cls: "badge-expert" },
};

export function Badge({ info }) {
  if (!info) return null;
  return <span className={`badge ${info.cls}`}>{info.label}</span>;
}

export function ProbBars({ items, title }) {
  return (
    <div className="probs">
      {title && <div className="small muted">{title}</div>}
      {items.map((t) => (
        <div key={t.label} className="prob-row">
          <span className="prob-name">{t.name}</span>
          <span className="prob-track"><span className="prob-fill" style={{ width: `${Math.round(t.prob * 100)}%` }} /></span>
          <span className="prob-val">{Math.round(t.prob * 100)}%</span>
        </div>
      ))}
    </div>
  );
}

/** Shows the paper's pipeline for one case: 3 model votes -> ensemble -> road. */
export function PipelineTrace({ d }) {
  const votes = Object.entries(d.per_model || {});
  return (
    <div className="trace">
      <div className="trace-step">
        <div className="small muted">1 · Three models</div>
        {votes.map(([m, c]) => (
          <div key={m} className="small"><code>{m}</code> → {c}</div>
        ))}
      </div>
      <div className="trace-step">
        <div className="small muted">2 · Ensemble</div>
        <div className="small">Models agreeing: <b>{Math.round((d.agree || 0) * 100)}%</b></div>
        <div className="small">Top confidence: <b>{Math.round(d.start_top[0].prob * 100)}%</b></div>
      </div>
      <div className="trace-step">
        <div className="small muted">3 · Router</div>
        <Badge info={ROAD_INFO[d.road]} />
        <div className="small muted">{ROAD_INFO[d.road]?.text}</div>
      </div>
    </div>
  );
}

export function ErrorBox({ error }) {
  if (!error) return null;
  return <div className="error">{error}</div>;
}
