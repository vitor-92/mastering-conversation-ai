import { Link } from "react-router-dom";
import { api } from "../../api/client";
import { PageHeader } from "../../components/PageHeader";
import { Async } from "../../components/Status";
import { LEVEL_LABEL, groupByLevel } from "../../lib/format";
import { useAsync } from "../../lib/useAsync";

export function LessonsPage() {
  const [lessons, reload] = useAsync(() => api.lessons(), []);

  return (
    <>
      <PageHeader
        title="Lições"
        subtitle="A teoria por trás dos erros mais comuns de quem fala português. Cada correção na conversa aponta para a lição certa."
      />
      <Async state={lessons} onRetry={reload}>
        {(data) =>
          groupByLevel(data).map(([level, group]) => (
            <section key={level} className="section" aria-labelledby={`lessons-${level}`}>
              <h2 id={`lessons-${level}`} className="section-title">
                {LEVEL_LABEL[level]}
              </h2>
              <ul className="list-plain">
                {group.map((l) => (
                  <li key={l.id}>
                    <Link to={`/lessons/${l.id}`} className="row-link row-link-stacked">
                      <span className="row-title">{l.title}</span>
                      <span className="muted small">{l.summary}</span>
                    </Link>
                  </li>
                ))}
              </ul>
            </section>
          ))
        }
      </Async>
    </>
  );
}
