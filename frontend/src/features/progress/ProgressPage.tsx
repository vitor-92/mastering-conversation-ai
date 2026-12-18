import { Link } from "react-router-dom";
import { api } from "../../api/client";
import { PageHeader } from "../../components/PageHeader";
import { Async } from "../../components/Status";
import { useAsync } from "../../lib/useAsync";

export function ProgressPage() {
  const [progress, reload] = useAsync(() => api.progress(), []);

  return (
    <>
      <PageHeader title="Progresso" subtitle="Onde você mais erra e o que estudar a seguir." />
      <Async state={progress} onRetry={reload}>
        {(p) => {
          const max = Math.max(1, ...p.errors_by_category.map((e) => e.count));
          return (
            <>
              <div className="stats">
                <Stat label="Conversas" value={p.sessions} />
                <Stat label="Frases ditas" value={p.messages_sent} />
                <Stat
                  label="Taxa de acerto"
                  value={
                    p.messages_analysed
                      ? `${Math.round((p.messages_correct / p.messages_analysed) * 100)}%`
                      : "–"
                  }
                />
                <Stat label="Cartões para revisar" value={p.cards_due} link="/review" />
              </div>

              <section className="panel section" aria-labelledby="errors-title">
                <h2 id="errors-title" className="panel-title">
                  Erros por categoria
                </h2>
                {p.errors_by_category.length === 0 ? (
                  <p className="muted">Nenhum erro registrado ainda. Comece uma conversa!</p>
                ) : (
                  <ul className="bars">
                    {p.errors_by_category.map((e) => (
                      <li key={e.category}>
                        <div className="bar-label">
                          <span>{e.name}</span>
                          <span className="bar-value">{e.count}</span>
                        </div>
                        <div className="bar-track" aria-hidden="true">
                          <div
                            className="bar-fill"
                            style={{ width: `${(e.count / max) * 100}%` }}
                          />
                        </div>
                        {e.lesson_id && (
                          <Link to={`/lessons/${e.lesson_id}`} className="small">
                            Estudar esta lição
                          </Link>
                        )}
                      </li>
                    ))}
                  </ul>
                )}
              </section>
            </>
          );
        }}
      </Async>
    </>
  );
}

function Stat({ label, value, link }: { label: string; value: number | string; link?: string }) {
  const body = (
    <>
      <span className="stat-label">{label}</span>
      <span className="stat-value">{value}</span>
    </>
  );
  return link ? (
    <Link to={link} className="stat stat-link">
      {body}
    </Link>
  ) : (
    <div className="stat">{body}</div>
  );
}
