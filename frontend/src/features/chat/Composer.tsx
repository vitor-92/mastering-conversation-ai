import { Loader2, Mic, Send, Square, X } from "lucide-react";
import { useRef, useState, type CSSProperties } from "react";
import { ApiError, api } from "../../api/client";
import { usePreferences } from "../../lib/preferences";
import { canRecord, useRecorder } from "../voice/useRecorder";

const MAX_SECONDS = 60;

interface Props {
  draft: string;
  onDraft: (text: string) => void;
  /** Send typed or transcribed text. `spoken` marks a voice message. */
  onSend: (text: string, spoken: boolean) => void;
  /** Called when the learner starts talking (e.g. to silence the tutor). */
  onRecordStart: () => void;
  busy: boolean;
}

/** Voice-first message box: record, transcribe, send. Typing still works. */
export function Composer({ draft, onDraft, onSend, onRecordStart, busy }: Props) {
  const { preferences, speech } = usePreferences();
  const [transcribing, setTranscribing] = useState(false);
  const [voiceError, setVoiceError] = useState<string | null>(null);
  const inputRef = useRef<HTMLTextAreaElement>(null);
  const recorder = useRecorder(MAX_SECONDS, () => void finishRecording());

  const sttReady = canRecord && Boolean(speech?.stt_model);
  const recording = recorder.status === "recording";
  const micDisabled = !sttReady || busy || transcribing || recorder.status === "starting";

  async function startRecording() {
    setVoiceError(null);
    onRecordStart();
    await recorder.start();
  }

  async function finishRecording() {
    const blob = await recorder.stop();
    if (!blob) return;
    setTranscribing(true);
    try {
      const { text } = await api.transcribe(blob);
      if (preferences.autoSend) onSend(text, true);
      else {
        onDraft(draft ? `${draft} ${text}` : text);
        inputRef.current?.focus();
      }
    } catch (e) {
      setVoiceError(transcriptionError(e));
    } finally {
      setTranscribing(false);
    }
  }

  function submitTyped() {
    const text = draft.trim();
    if (text && !busy) onSend(text, false);
  }

  const micTitle = !canRecord
    ? "Este navegador não permite gravar áudio"
    : !speech?.stt_model
      ? "Reconhecimento de voz indisponível no servidor"
      : "Falar (grave sua frase em inglês)";

  return (
    <div className="composer-wrap">
      <form
        className={`composer${recording ? " composer-recording" : ""}`}
        onSubmit={(e) => {
          e.preventDefault();
          submitTyped();
        }}
      >
        {recording ? (
          <div className="rec-status" role="status" aria-live="polite">
            <span className="rec-dot" aria-hidden="true" />
            <span>Ouvindo…</span>
            <span className="rec-time">{clock(recorder.elapsed)}</span>
            <LevelBars level={recorder.level} />
          </div>
        ) : transcribing ? (
          <div className="rec-status" role="status">
            <Loader2 size={16} className="spin" aria-hidden="true" />
            <span>Transcrevendo sua fala…</span>
          </div>
        ) : (
          <>
            <label htmlFor="composer-input" className="sr-only">
              Sua mensagem em inglês
            </label>
            <textarea
              id="composer-input"
              ref={inputRef}
              lang="en"
              rows={1}
              maxLength={1000}
              placeholder={
                sttReady ? "Fale pelo microfone ou digite em inglês…" : "Escreva em inglês…"
              }
              value={draft}
              onChange={(e) => onDraft(e.target.value)}
              onKeyDown={(e) => {
                if (e.key === "Enter" && !e.shiftKey) {
                  e.preventDefault();
                  submitTyped();
                }
              }}
              disabled={busy}
            />
          </>
        )}

        {recording ? (
          <>
            <button
              type="button"
              className="icon-btn icon-btn-lg"
              onClick={recorder.cancel}
              aria-label="Descartar gravação"
              title="Descartar"
            >
              <X size={18} />
            </button>
            <button
              type="button"
              className="mic-btn mic-btn-active"
              onClick={() => void finishRecording()}
              aria-label="Parar e enviar"
              title="Parar e enviar"
              style={{ "--level": recorder.level } as CSSProperties}
            >
              <Square size={18} fill="currentColor" />
            </button>
          </>
        ) : (
          <>
            {draft.trim() && (
              <button
                type="submit"
                className="icon-btn icon-btn-lg icon-btn-accent"
                disabled={busy}
                aria-label="Enviar mensagem"
                title="Enviar (Enter)"
              >
                <Send size={18} />
              </button>
            )}
            <button
              type="button"
              className="mic-btn"
              onClick={() => void startRecording()}
              disabled={micDisabled}
              aria-label="Falar"
              title={micTitle}
            >
              {recorder.status === "starting" ? (
                <Loader2 size={20} className="spin" />
              ) : (
                <Mic size={20} />
              )}
            </button>
          </>
        )}
      </form>
      {(voiceError ?? recorder.error) && (
        <p className="composer-error" role="alert">
          {voiceError ?? recorder.error}
        </p>
      )}
      {!recording && !transcribing && sttReady && (
        <p className="composer-hint">
          Toque no microfone, fale e toque de novo para enviar ·{" "}
          {preferences.autoSend ? "envio automático" : "você revisa antes de enviar"}
        </p>
      )}
    </div>
  );
}

function LevelBars({ level }: { level: number }) {
  const bars = [0.5, 0.8, 1, 0.8, 0.5];
  return (
    <span className="level-bars" aria-hidden="true">
      {bars.map((weight, i) => (
        <span
          key={i}
          style={{ transform: `scaleY(${0.15 + Math.min(1, level * weight) * 0.85})` }}
        />
      ))}
    </span>
  );
}

function clock(seconds: number): string {
  const s = Math.floor(seconds);
  return `${Math.floor(s / 60)}:${String(s % 60).padStart(2, "0")}`;
}

function transcriptionError(e: unknown): string {
  if (e instanceof ApiError) {
    if (e.status === 422 && /no speech/i.test(e.detail)) {
      return "Não ouvi nada. Fale mais perto do microfone e tente de novo.";
    }
    if (e.status === 422 && /too short/i.test(e.detail)) {
      return "A gravação ficou curta demais. Segure um pouco mais.";
    }
    if (e.status === 503) return `Reconhecimento de voz indisponível: ${e.detail}`;
    return `Não foi possível transcrever: ${e.detail}`;
  }
  return "Não foi possível transcrever o áudio.";
}
