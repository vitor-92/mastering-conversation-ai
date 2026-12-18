import { Activity, ArrowRight, CheckCircle2, MessageCircle } from "lucide-react";
import type { ReactNode } from "react";
import { Link } from "react-router-dom";
import { api } from "../../api/client";
import type { ProgressResponse, SessionListItem } from "../../api/types";
import { PageHeader } from "../../components/PageHeader";
import { formatDate } from "../../lib/format";
import { useAsync, type AsyncState } from "../../lib/useAsync";

export function HomePage() {
  const [progress] = useAsync(() => api.progress(), []);
  const [sessions] = useAsync(() => api.sessions(), []);

  return (
    <>
      <PageHeader title="Início" subtitle="Seu treino de conversação em inglês, num relance." />

      <Stats progress={progress} />

      <div className="panels">
        <section className="panel" aria-labelledby="how-title">
          <h2 id="how-title" className="panel-title">
            Da conversa à fluência
          </h2>
          <ol className="steps">
            <Step
              n={1}
              to="/practice"
              title="Escolha uma situação"
              text="Café, entrevista de emprego, check-in no hotel e mais."
            />
            <Step
              n={2}
              to="/practice"
              title="Converse falando"
              text="Grave sua fala; a IA responde em voz alta e corrige cada frase."
            />
            <Step
              n={3}
              to="/review"
              title="Revise seus erros"
              text="Cada erro vira um cartão de revisão espaçada, com a lição certa."
            />
          </ol>
        </section>

        <section className="panel" aria-labelledby="activity-title">
          <h2 id="activity-title" className="panel-title">
            Atividade recente
          </h2>
          <RecentActivity sessions={sessions} />
        </section>
      </div>
    </>
  );
}

function Stats({ progress }: { progress: AsyncState<ProgressResponse> }) {
  const p = progress.status === "ready" ? progress.data : null;
  const accuracy =
    p && p.messages_analysed > 0
      ? `${Math.round((p.messages_correct / p.messages_analysed) * 100)}%`
      : null;
  return (
    <div className="stats" aria-busy={progress.status === "loading"}>
      <StatCard
        label="Conversas"
        value={p?.sessions}
        caption={p?.sessions ? "sessões iniciadas" : "Nenhuma ainda"}
      />
      <StatCard
        label="Frases ditas"
        value={p?.messages_sent}
        caption={p?.messages_sent ? "mensagens suas" : "Nenhuma ainda"}
      />
      <StatCard
        label="Taxa de acerto"
        value={accuracy}
        caption={accuracy ? "frases sem erro" : "Sem dados ainda"}
      />
      <StatCard
        label="Para revisar"
        value={p?.cards_due}
        caption={p ? `${p.cards_total} cartões no total` : "Sem dados ainda"}
        to="/review"
      />
    </div>
  );
}

function StatCard({
  label,
  value,
  caption,
  to,
}: {
  label: string;
  value: number | string | null | undefined;
  caption: string;
  to?: string;
}) {
  const empty = value === undefined || value === null || value === 0;
  const body: ReactNode = (
    <>
      <span className="stat-label">{label}</span>
      <span className={`stat-value${empty ? " stat-empty" : ""}`}>{empty ? "–" : value}</span>
      <span className="stat-caption">{caption}</span>
    </>
  );
  return to ? (
    <Link to={to} className="stat stat-link">
      {body}
    </Link>
  ) : (
    <div className="stat">{body}</div>
  );
}

function Step({ n, to, title, text }: { n: number; to: string; title: string; text: string }) {
  return (
    <li>
      <Link to={to} className="step">
        <span className="step-number" aria-hidden="true">
          {n}
        </span>
        <span className="step-body">
          <span className="step-title">{title}</span>
          <span className="step-text">{text}</span>
        </span>
        <ArrowRight size={16} className="step-arrow" aria-hidden="true" />
      </Link>
    </li>
  );
}

function RecentActivity({ sessions }: { sessions: AsyncState<SessionListItem[]> }) {
  if (sessions.status === "loading") return <p className="muted">Carregando…</p>;
  const items = sessions.status === "ready" ? sessions.data.slice(0, 5) : [];
  if (items.length === 0) {
    return (
      <div className="empty-state">
        <span className="icon-tile" aria-hidden="true">
          <Activity size={20} />
        </span>
        <h3>Nada por aqui ainda</h3>
        <p>Suas conversas, correções e revisões aparecem aqui conforme você pratica.</p>
        <Link to="/practice" className="btn btn-primary">
          Começar a conversar
        </Link>
      </div>
    );
  }
  return (
    <ul className="activity">
      {items.map(({ session, scenario_title }) => {
        const ended = Boolean(session.ended_at);
        return (
          <li key={session.id}>
            <Link to={`/sessions/${session.id}`} className="activity-row">
              <span className="icon-tile icon-tile-sm" aria-hidden="true">
                {ended ? <CheckCircle2 size={16} /> : <MessageCircle size={16} />}
              </span>
              <span className="activity-body">
                <span className="activity-title">{scenario_title}</span>
                <span className="activity-meta">
                  {session.level} · {formatDate(session.created_at)}
                </span>
              </span>
              <span className={`pill ${ended ? "" : "pill-accent"}`}>
                {ended ? "Concluída" : "Continuar"}
              </span>
            </Link>
          </li>
        );
      })}
    </ul>
  );
}
