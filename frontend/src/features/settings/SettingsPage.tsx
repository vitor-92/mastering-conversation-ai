import { Cpu, Mic, Play, Volume2 } from "lucide-react";
import type { ReactNode } from "react";
import { api } from "../../api/client";
import type { Voice } from "../../api/types";
import { PageHeader } from "../../components/PageHeader";
import { effectiveVoice, usePreferences } from "../../lib/preferences";
import { useAsync } from "../../lib/useAsync";
import { useVoice } from "../voice/useVoice";

const SAMPLE = "Hi! Nice to meet you. What would you like to talk about today?";

const ACCENT_LABEL: Record<string, string> = {
  "en-US": "Inglês americano",
  "en-GB": "Inglês britânico",
};

export function SettingsPage() {
  const { preferences, update, speech } = usePreferences();
  const { player, serverVoice } = useVoice();
  const [health] = useAsync(() => api.health(), []);
  const selected = effectiveVoice(preferences, speech);

  const voicesByAccent = new Map<string, Voice[]>();
  for (const v of speech?.voices ?? []) {
    voicesByAccent.set(v.accent, [...(voicesByAccent.get(v.accent) ?? []), v]);
  }

  return (
    <>
      <PageHeader
        title="Ajustes"
        subtitle="Voz do tutor e comportamento da conversa. Fica salvo neste navegador."
      />

      <div className="settings">
        <Section icon={<Volume2 size={18} />} title="Voz do tutor">
          {serverVoice ? (
            <>
              <p className="muted small">
                Vozes neurais geradas no seu computador ({speech?.tts_model}). Clique para ouvir.
              </p>
              {[...voicesByAccent].map(([accent, voices]) => (
                <fieldset key={accent} className="voice-group">
                  <legend>{ACCENT_LABEL[accent] ?? accent}</legend>
                  <div className="voice-grid">
                    {voices.map((v) => (
                      <label
                        key={v.id}
                        className={`voice-option${selected === v.id ? " voice-selected" : ""}`}
                      >
                        <input
                          type="radio"
                          name="voice"
                          value={v.id}
                          checked={selected === v.id}
                          onChange={() => {
                            update({ voice: v.id });
                            void sample(v.id);
                          }}
                        />
                        <span className="voice-name">{v.name}</span>
                        <span className="voice-meta">
                          {v.gender === "female" ? "feminina" : "masculina"}
                        </span>
                      </label>
                    ))}
                  </div>
                </fieldset>
              ))}
            </>
          ) : (
            <p className="notice">
              {speech
                ? `Vozes neurais indisponíveis (${speech.detail}). Usando as vozes do navegador.`
                : "Carregando vozes…"}
            </p>
          )}

          <div className="field">
            <label htmlFor="speed">
              Velocidade da fala <strong>{preferences.speed.toFixed(2)}×</strong>
            </label>
            <input
              id="speed"
              type="range"
              min={0.75}
              max={1.25}
              step={0.05}
              value={preferences.speed}
              onChange={(e) => update({ speed: Number(e.target.value) })}
            />
            <div className="range-labels">
              <span>mais devagar</span>
              <span>normal</span>
              <span>mais rápido</span>
            </div>
          </div>
          <button type="button" className="btn btn-sm" onClick={() => player.say(SAMPLE)}>
            <Play size={14} aria-hidden="true" /> Ouvir amostra
          </button>
        </Section>

        <Section icon={<Mic size={18} />} title="Conversa por voz">
          <Toggle
            checked={preferences.autoPlay}
            onChange={(autoPlay) => update({ autoPlay })}
            label="Ler as respostas em voz alta"
            hint="O tutor começa a falar já na primeira frase da resposta."
          />
          <Toggle
            checked={preferences.autoSend}
            onChange={(autoSend) => update({ autoSend })}
            label="Enviar automaticamente o que eu falar"
            hint="Desligue para revisar a transcrição antes de enviar."
          />
          <p className="muted small">
            Reconhecimento de fala: {speech?.stt_model ?? "indisponível"}. O áudio é transcrito no
            seu computador e não é guardado.
          </p>
        </Section>

        <Section icon={<Cpu size={18} />} title="Modelo de linguagem">
          {health.status === "ready" ? (
            <dl className="kv">
              <dt>Provedor</dt>
              <dd>{health.data.llm.provider}</dd>
              <dt>Modelo</dt>
              <dd>{health.data.llm.model}</dd>
              <dt>Correções</dt>
              <dd>{health.data.llm.corrector_model}</dd>
              <dt>Status</dt>
              <dd>{health.data.status === "ok" ? "disponível" : health.data.llm.detail}</dd>
            </dl>
          ) : (
            <p className="muted">Carregando…</p>
          )}
          <p className="muted small">
            O modelo é escolhido no servidor, no arquivo <code>.env</code>:{" "}
            <code>CONVERSA_LLM_PROVIDER</code> (<code>openai_compatible</code> para Ollama/LM
            Studio, <code>claude_code</code> para sua assinatura do Claude) e{" "}
            <code>CONVERSA_CLAUDE_MODEL</code> ou <code>CONVERSA_LLM_MODEL</code>.
          </p>
        </Section>
      </div>
    </>
  );

  async function sample(voice: string) {
    player.stop();
    try {
      const blob = await api.synthesize({ text: SAMPLE, voice, speed: preferences.speed });
      void new Audio(URL.createObjectURL(blob)).play();
    } catch {
      // the sample is a convenience; the choice is saved either way
    }
  }
}

function Section({
  icon,
  title,
  children,
}: {
  icon: ReactNode;
  title: string;
  children: ReactNode;
}) {
  return (
    <section className="panel settings-section">
      <h2 className="panel-title">
        <span className="icon-tile icon-tile-sm" aria-hidden="true">
          {icon}
        </span>
        {title}
      </h2>
      {children}
    </section>
  );
}

function Toggle({
  checked,
  onChange,
  label,
  hint,
}: {
  checked: boolean;
  onChange: (checked: boolean) => void;
  label: string;
  hint: string;
}) {
  return (
    <label className="toggle">
      <input type="checkbox" checked={checked} onChange={(e) => onChange(e.target.checked)} />
      <span className="toggle-track" aria-hidden="true" />
      <span className="toggle-text">
        <span>{label}</span>
        <span className="muted small">{hint}</span>
      </span>
    </label>
  );
}
