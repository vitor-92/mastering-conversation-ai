import { ArrowRight, MessagesSquare } from "lucide-react";
import { useState } from "react";
import { useNavigate } from "react-router-dom";
import { api } from "../../api/client";
import type { Scenario } from "../../api/types";
import { PageHeader } from "../../components/PageHeader";
import { Async, ErrorState } from "../../components/Status";
import { LEVEL_LABEL, groupByLevel } from "../../lib/format";
import { useAsync } from "../../lib/useAsync";

export function PracticePage() {
  const [scenarios, reload] = useAsync(() => api.scenarios(), []);
  const [starting, setStarting] = useState<string | null>(null);
  const [error, setError] = useState<Error | null>(null);
  const navigate = useNavigate();

  async function start(scenario: Scenario) {
    setStarting(scenario.id);
    setError(null);
    try {
      const detail = await api.startSession(scenario.id);
      navigate(`/sessions/${detail.session.id}`);
    } catch (e) {
      setError(e as Error);
      setStarting(null);
    }
  }

  return (
    <>
      <PageHeader
        title="Conversar"
        subtitle="Escolha uma situação. Você fala em inglês, a IA responde em voz alta e corrige cada frase em português."
      />
      {error && <ErrorState error={error} />}
      <Async state={scenarios} onRetry={reload}>
        {(data) =>
          groupByLevel(data).map(([level, group]) => (
            <section key={level} className="section" aria-labelledby={`level-${level}`}>
              <h2 id={`level-${level}`} className="section-title">
                {LEVEL_LABEL[level]}
              </h2>
              <div className="grid">
                {group.map((s) => (
                  <article key={s.id} className="scenario-card">
                    <div className="scenario-head">
                      <span className="icon-tile icon-tile-sm" aria-hidden="true">
                        <MessagesSquare size={16} />
                      </span>
                      <span className="pill">{s.level}</span>
                    </div>
                    <h3>{s.title}</h3>
                    <p className="scenario-description">{s.description}</p>
                    <p className="scenario-goal">
                      <strong>Objetivo:</strong> {s.learner_goal}
                    </p>
                    <div className="card-footer">
                      <span className="muted small">{s.vocabulary.length} expressões</span>
                      <button
                        type="button"
                        className="btn btn-primary btn-sm"
                        onClick={() => void start(s)}
                        disabled={starting !== null}
                        aria-label={`Começar: ${s.title}`}
                      >
                        {starting === s.id ? "Abrindo…" : "Começar"}
                        <ArrowRight size={14} aria-hidden="true" />
                      </button>
                    </div>
                  </article>
                ))}
              </div>
            </section>
          ))
        }
      </Async>
    </>
  );
}
