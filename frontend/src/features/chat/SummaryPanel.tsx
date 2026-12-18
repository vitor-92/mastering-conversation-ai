import { Link } from "react-router-dom";
import type { SessionSummary } from "../../api/types";

export function SummaryPanel({ summary }: { summary: SessionSummary }) {
  const strengths = summary.strengths;
  const focusAreas = summary.focus_areas;
  const lessons = summary.recommended_lessons;
  return (
    <section className="card summary" aria-labelledby="summary-title">
      <h2 id="summary-title">Resumo da sessão</h2>
      <p>{summary.overview}</p>
      {strengths.length > 0 && (
        <>
          <h3>Pontos fortes</h3>
          <ul>
            {strengths.map((s, i) => (
              <li key={i}>{s}</li>
            ))}
          </ul>
        </>
      )}
      {focusAreas.length > 0 && (
        <>
          <h3>Para melhorar</h3>
          <ul>
            {focusAreas.map((s, i) => (
              <li key={i}>{s}</li>
            ))}
          </ul>
        </>
      )}
      {lessons.length > 0 && (
        <>
          <h3>Lições recomendadas</h3>
          <ul className="list-inline">
            {lessons.map((id) => (
              <li key={id}>
                <Link to={`/lessons/${id}`} className="chip chip-link">
                  {id}
                </Link>
              </li>
            ))}
          </ul>
        </>
      )}
      <div className="card-footer">
        <Link to="/review" className="btn">
          Revisar erros
        </Link>
        <Link to="/" className="btn btn-primary">
          Nova conversa
        </Link>
      </div>
    </section>
  );
}
