import { useEffect, useState } from "react";
import { Link } from "react-router-dom";
import { api, imageUrl } from "../api";
import { Badge, ErrorBox, STATUS_INFO } from "../components/Bits";

export default function History() {
  const [rows, setRows] = useState(null);
  const [error, setError] = useState("");

  useEffect(() => {
    api("/api/diagnoses").then(setRows).catch((e) => setError(e.message));
  }, []);

  if (error) return <ErrorBox error={error} />;
  if (!rows) return <p className="muted center">Loading…</p>;

  return (
    <div>
      <h1>Your diagnoses</h1>
      {rows.length === 0 && <p className="muted">No diagnoses yet. <Link to="/">Check your first leaf</Link>.</p>}
      <div className="list">
        {rows.map((d) => (
          <Link key={d.id} to={`/diagnosis/${d.id}`} className="list-item">
            <img src={imageUrl(d.image_url)} alt="" />
            <div>
              <b>{d.disease || d.expert_disease || (d.status === "asking" ? "Waiting for your answer" : "Not identified")}</b>
              <div className="small muted">{new Date(d.created_at).toLocaleString()}</div>
            </div>
            <Badge info={STATUS_INFO[d.status]} />
          </Link>
        ))}
      </div>
    </div>
  );
}
