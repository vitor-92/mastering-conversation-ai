import { ArrowLeft, Mic, Square, Target, Volume2, VolumeX } from "lucide-react";
import { useEffect, useReducer, useRef, useState } from "react";
import { Link, useParams } from "react-router-dom";
import { ApiError, api } from "../../api/client";
import { streamTurn } from "../../api/sse";
import type { Message, SessionDetail, SessionSummary } from "../../api/types";
import { Async } from "../../components/Status";
import { LEVEL_LABEL, seconds } from "../../lib/format";
import { usePreferences } from "../../lib/preferences";
import { useAsync } from "../../lib/useAsync";
import { useVoice } from "../voice/useVoice";
import { Composer } from "./Composer";
import { FeedbackCard } from "./FeedbackCard";
import { SummaryPanel } from "./SummaryPanel";
import { chatReducer, initialChat, type ChatState, type TurnError } from "./turnReducer";

export function ChatPage() {
  const { sessionId = "" } = useParams();
  const [detail, reload] = useAsync(() => api.session(sessionId), [sessionId]);

  return (
    <Async state={detail} onRetry={reload}>
      {(data) => <Conversation key={data.session.id} detail={data} />}
    </Async>
  );
}

/** Keyed by session id: state is initialised once from the loaded session. */
function Conversation({ detail }: { detail: SessionDetail }) {
  const { session, scenario } = detail;
  const sessionId = session.id;
  const [state, dispatch] = useReducer(chatReducer, initialChat, (init) =>
    chatReducer(init, { type: "load", detail }),
  );
  const [draft, setDraft] = useState("");
  const [summary, setSummary] = useState<SessionSummary | null>(session.summary ?? null);
  const [ending, setEnding] = useState(false);
  const [endError, setEndError] = useState<string | null>(null);
  const [spokenIds, setSpokenIds] = useState<Set<string>>(new Set());
  const [voicedId, setVoicedId] = useState<string | null>(null);
  const { preferences, update } = usePreferences();
  const { player, speaking } = useVoice();
  const abortRef = useRef<AbortController | null>(null);
  const bottomRef = useRef<HTMLDivElement>(null);

  useEffect(() => {
    const reduced = window.matchMedia?.("(prefers-reduced-motion: reduce)").matches;
    bottomRef.current?.scrollIntoView?.({ behavior: reduced ? "auto" : "smooth", block: "end" });
  }, [state.messages.length, state.streaming, state.corrections]);

  useEffect(() => () => abortRef.current?.abort(), []);

  async function send(content: string, spoken: boolean) {
    if (!content.trim() || state.sending) return;
    if (!spoken) setDraft("");
    player.stop();
    dispatch({ type: "send" });
    const controller = new AbortController();
    abortRef.current = controller;
    const autoPlay = preferences.autoPlay;
    let reply = "";
    try {
      await streamTurn(
        sessionId,
        content.trim(),
        (event) => {
          dispatch({ type: "event", event });
          if (event.type === "user_message" && spoken) {
            setSpokenIds((ids) => new Set(ids).add(event.message.id));
          } else if (event.type === "token" && autoPlay) {
            reply += event.text;
            player.feed(reply); // start speaking at the first full sentence
          } else if (event.type === "assistant_message" && autoPlay) {
            player.finish(event.message.content);
            setVoicedId(event.message.id);
          }
        },
        controller.signal,
      );
      dispatch({ type: "finished" });
    } catch (e) {
      if (controller.signal.aborted) return;
      if (!spoken) setDraft(content);
      dispatch({ type: "failed", detail: e instanceof ApiError ? e.detail : String(e) });
    }
  }

  async function end() {
    player.stop();
    setEnding(true);
    setEndError(null);
    try {
      setSummary(await api.endSession(sessionId));
    } catch (e) {
      setEndError(e instanceof ApiError ? e.detail : String(e));
    } finally {
      setEnding(false);
    }
  }

  function toggleVoice(message: Message) {
    if (speaking && voicedId === message.id) {
      player.stop();
      return;
    }
    setVoicedId(message.id);
    player.say(message.content);
  }

  const ended = summary !== null;

  return (
    <div className="chat">
      <section className="chat-main" aria-label="Conversa">
        <header className="chat-header">
          <Link to="/practice" className="icon-btn" aria-label="Voltar para as situações">
            <ArrowLeft size={18} />
          </Link>
          <div className="chat-heading">
            <p className="eyebrow">{LEVEL_LABEL[session.level]}</p>
            <h1>{scenario.title}</h1>
          </div>
          <div className="chat-actions">
            <button
              type="button"
              className={`icon-btn${preferences.autoPlay ? " icon-btn-on" : ""}`}
              aria-pressed={preferences.autoPlay}
              onClick={() => {
                if (preferences.autoPlay) player.stop();
                update({ autoPlay: !preferences.autoPlay });
              }}
              title={
                preferences.autoPlay
                  ? "Respostas em voz alta: ligado"
                  : "Respostas em voz alta: desligado"
              }
            >
              {preferences.autoPlay ? <Volume2 size={18} /> : <VolumeX size={18} />}
              <span className="sr-only">Ler respostas em voz alta</span>
            </button>
            {!ended && (
              <button
                type="button"
                className="btn btn-sm"
                onClick={() => void end()}
                disabled={ending || state.sending}
              >
                {ending ? "Gerando resumo…" : "Encerrar"}
              </button>
            )}
          </div>
        </header>
        {endError && <p className="notice notice-error">Não foi possível encerrar: {endError}</p>}

        <details className="chat-brief">
          <summary>
            <Target size={15} aria-hidden="true" /> Objetivo e expressões úteis
          </summary>
          <ScenarioBrief scenario={scenario} onSay={(text) => player.say(text)} />
        </details>

        <ol className="messages">
          {state.messages.map((m) => (
            <MessageItem
              key={m.id}
              message={m}
              state={state}
              spoken={spokenIds.has(m.id)}
              voicing={speaking && voicedId === m.id}
              onVoice={() => toggleVoice(m)}
            />
          ))}
          {state.sending && state.currentUserId && (
            <li className="bubble bubble-assistant" lang="en">
              <span aria-live="polite">{state.streaming}</span>
              <span className="caret" aria-hidden="true" />
            </li>
          )}
        </ol>
        <div ref={bottomRef} />

        {state.requestError && (
          <div className="notice notice-error" role="alert">
            Não foi possível enviar: {state.requestError}
          </div>
        )}

        {ended ? (
          <SummaryPanel summary={summary} />
        ) : (
          <Composer
            draft={draft}
            onDraft={setDraft}
            onSend={(text, spoken) => void send(text, spoken)}
            onRecordStart={() => player.stop()}
            busy={state.sending}
          />
        )}
      </section>

      <aside className="chat-aside" aria-label="Sobre a situação">
        <ScenarioBrief scenario={scenario} onSay={(text) => player.say(text)} />
      </aside>
    </div>
  );
}

/** Situation, goal and vocabulary: a side column on wide screens, collapsible on small ones. */
function ScenarioBrief({
  scenario,
  onSay,
}: {
  scenario: SessionDetail["scenario"];
  onSay: (text: string) => void;
}) {
  return (
    <>
      <div className="panel">
        <p className="small muted">{scenario.description}</p>
        <div className="goal">
          <Target size={16} aria-hidden="true" />
          <p>
            <strong>Seu objetivo:</strong> {scenario.learner_goal}
          </p>
        </div>
      </div>
      {scenario.vocabulary.length > 0 && (
        <div className="panel">
          <h2 className="panel-title">Expressões úteis</h2>
          <dl className="vocab">
            {scenario.vocabulary.map((v) => (
              <div key={v.term}>
                <dt lang="en">
                  <button
                    type="button"
                    className="vocab-term"
                    onClick={() => onSay(v.term)}
                    title="Ouvir"
                  >
                    {v.term}
                    <Volume2 size={13} aria-hidden="true" />
                  </button>
                </dt>
                <dd>{v.translation}</dd>
              </div>
            ))}
          </dl>
        </div>
      )}
    </>
  );
}

function MessageItem({
  message,
  state,
  spoken,
  voicing,
  onVoice,
}: {
  message: Message;
  state: ChatState;
  spoken: boolean;
  voicing: boolean;
  onVoice: () => void;
}) {
  if (message.role === "assistant") {
    return (
      <li className={`bubble bubble-assistant${voicing ? " bubble-voicing" : ""}`} lang="en">
        <span>{message.content}</span>
        <button
          type="button"
          className="bubble-voice"
          onClick={onVoice}
          aria-label={voicing ? "Parar áudio" : "Ouvir esta mensagem"}
          title={voicing ? "Parar" : "Ouvir"}
        >
          {voicing ? <Square size={12} fill="currentColor" /> : <Volume2 size={14} />}
        </button>
      </li>
    );
  }

  const errors = state.errors[message.id] ?? [];
  const timings = state.timings[message.id];
  const inProgress = state.currentUserId === message.id;
  return (
    <li className="turn-user">
      <div className="bubble bubble-user" lang="en">
        {spoken && <Mic size={13} className="bubble-mic" aria-label="Mensagem falada" />}
        {message.content}
      </div>
      <FeedbackCard
        correction={state.corrections[message.id]}
        cardCreated={state.cardsCreated[message.id]}
        pending={inProgress}
        failed={errors.some((e) => e.stage === "corrector")}
      />
      {errors.map((e, i) => (
        <p key={i} className="notice notice-error small" role="alert">
          {errorMessage(e)}
        </p>
      ))}
      {timings && <Timings timings={timings} />}
    </li>
  );
}

function errorMessage(e: TurnError): string {
  const who = e.stage === "tutor" ? "O parceiro de conversa" : "A correção";
  return `${who} não respondeu: ${e.detail}`;
}

function Timings({ timings }: { timings: Record<string, number> }) {
  const parts = [
    seconds(timings.tutor_first_token) && `1ª palavra ${seconds(timings.tutor_first_token)}`,
    seconds(timings.tutor_total) && `resposta ${seconds(timings.tutor_total)}`,
    seconds(timings.corrector) && `correção ${seconds(timings.corrector)}`,
  ].filter(Boolean);
  if (parts.length === 0) return null;
  return <p className="timings">{parts.join(" · ")}</p>;
}
