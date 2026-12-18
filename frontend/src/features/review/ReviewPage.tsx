import { CheckCircle2, PartyPopper } from "lucide-react";
import { useState } from "react";
import { Link } from "react-router-dom";
import { ApiError, api } from "../../api/client";
import type { Grade, ReviewCard } from "../../api/types";
import { PageHeader } from "../../components/PageHeader";
import { Async } from "../../components/Status";
import { useCategories } from "../../lib/categories";
import { useAsync } from "../../lib/useAsync";

const GRADES: { grade: Grade; label: string; hint: string }[] = [
  { grade: "again", label: "Errei", hint: "volta em 10 min" },
  { grade: "hard", label: "Difícil", hint: "intervalo menor" },
  { grade: "good", label: "Bom", hint: "intervalo normal" },
  { grade: "easy", label: "Fácil", hint: "intervalo maior" },
];

export function ReviewPage() {
  const [due, reload] = useAsync(() => api.dueReviews(), []);

  return (
    <>
      <PageHeader
        title="Revisão"
        subtitle="Cada frase que você errou nas conversas vira um cartão. Tente corrigir de cabeça antes de revelar a resposta."
      />
      <Async state={due} onRetry={reload}>
        {(cards) => (
          <ReviewSession key={cards.map((c) => c.id).join()} cards={cards} onDone={reload} />
        )}
      </Async>
    </>
  );
}

function ReviewSession({ cards, onDone }: { cards: ReviewCard[]; onDone: () => void }) {
  const [index, setIndex] = useState(0);
  const [revealed, setRevealed] = useState(false);
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState<string | null>(null);
  const categories = useCategories();

  if (cards.length === 0) {
    return (
      <div className="panel empty-state">
        <span className="icon-tile" aria-hidden="true">
          <PartyPopper size={20} />
        </span>
        <h3>Nenhum cartão para revisar agora</h3>
        <p>Converse mais um pouco: cada erro vira um cartão aqui.</p>
        <Link to="/practice" className="btn btn-primary">
          Conversar
        </Link>
      </div>
    );
  }

  const card = cards[index];
  if (!card) {
    return (
      <div className="panel empty-state">
        <span className="icon-tile" aria-hidden="true">
          <CheckCircle2 size={20} />
        </span>
        <h3>Revisão concluída</h3>
        <p>{cards.length} cartões revisados.</p>
        <button type="button" className="btn btn-primary" onClick={onDone}>
          Ver se há mais
        </button>
      </div>
    );
  }

  async function grade(g: Grade) {
    if (!card) return;
    setBusy(true);
    setError(null);
    try {
      await api.grade(card.id, g);
      setIndex((i) => i + 1);
      setRevealed(false);
    } catch (e) {
      setError(e instanceof ApiError ? e.detail : String(e));
    } finally {
      setBusy(false);
    }
  }

  return (
    <section className="panel review-card" aria-live="polite">
      <p className="muted small">
        Cartão {index + 1} de {cards.length}
      </p>
      <h2 className="review-label">Corrija a frase</h2>
      <p className="review-prompt" lang="en">
        {card.prompt}
      </p>
      <div className="list-inline">
        {card.categories.map((c) => (
          <span key={c} className="chip">
            {categories.get(c)?.name ?? c}
          </span>
        ))}
      </div>

      {revealed ? (
        <>
          <p className="review-answer" lang="en">
            {card.answer}
          </p>
          <p className="small">{card.explanation}</p>
          <p className="muted small">Como foi?</p>
          <div className="grade-buttons">
            {GRADES.map((g) => (
              <button
                key={g.grade}
                type="button"
                className={`btn grade-${g.grade}`}
                onClick={() => void grade(g.grade)}
                disabled={busy}
                title={g.hint}
              >
                {g.label}
              </button>
            ))}
          </div>
        </>
      ) : (
        <button type="button" className="btn btn-primary" onClick={() => setRevealed(true)}>
          Mostrar resposta
        </button>
      )}
      {error && <p className="error-text small">{error}</p>}
    </section>
  );
}
