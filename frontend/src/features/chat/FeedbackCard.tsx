import { Link } from "react-router-dom";
import type { Correction } from "../../api/types";
import { useCategories } from "../../lib/categories";

interface Props {
  correction: Correction | undefined;
  cardCreated?: boolean;
  pending?: boolean;
  failed?: boolean;
}

/** Inline feedback shown under each learner message. */
export function FeedbackCard({ correction, cardCreated, pending, failed }: Props) {
  const categories = useCategories();

  if (!correction) {
    if (failed) {
      return <p className="feedback feedback-muted">Não foi possível analisar esta frase.</p>;
    }
    if (pending) {
      return (
        <p className="feedback feedback-muted" role="status">
          Analisando sua frase…
        </p>
      );
    }
    return null;
  }

  if (correction.is_correct) {
    return (
      <div className="feedback feedback-ok">
        <span aria-hidden="true">✅</span> Perfeito!
        {correction.tip && <span className="muted"> {correction.tip}</span>}
      </div>
    );
  }

  return (
    <div className="feedback feedback-issues">
      <p className="feedback-corrected">
        <span className="label">Versão corrigida:</span> {correction.corrected_text}
      </p>
      <ul className="issues">
        {correction.issues.map((issue, i) => {
          const category = categories.get(issue.category);
          return (
            <li key={i}>
              <span className="issue-diff">
                <del>{issue.original}</del> <span aria-hidden="true">→</span>{" "}
                <ins>{issue.corrected}</ins>
              </span>
              <span className="issue-explanation">{issue.explanation}</span>
              <span className="issue-meta">
                <span className="chip">{category?.name ?? issue.category}</span>
                {category?.lesson && (
                  <Link to={`/lessons/${category.lesson}`} className="small">
                    Ver lição
                  </Link>
                )}
              </span>
            </li>
          );
        })}
      </ul>
      {correction.tip && <p className="tip">💡 {correction.tip}</p>}
      {cardCreated && <span className="badge">Card de revisão criado</span>}
    </div>
  );
}
