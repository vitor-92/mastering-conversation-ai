import { AlertTriangle, Info } from "lucide-react";
import type { HealthResponse } from "../api/types";
import type { AsyncState } from "../lib/useAsync";

/** Explains, in plain words, when the model is missing or in demo mode. */
export function HealthBanner({ state }: { state: AsyncState<HealthResponse> }) {
  if (state.status === "loading") return null;
  if (state.status === "error") {
    return (
      <div className="banner banner-error" role="alert">
        <AlertTriangle size={16} aria-hidden="true" />
        <span>
          <strong>Servidor fora do ar.</strong> Inicie o backend com <code>uv run conversa</code> na
          pasta <code>backend/</code>.
        </span>
      </div>
    );
  }

  const { llm, status } = state.data;
  if (llm.provider === "demo") {
    return (
      <div className="banner" role="status">
        <Info size={16} aria-hidden="true" />
        <span>
          <strong>Modo demo:</strong> as respostas são fixas e a correção usa regras simples. Para
          conversar de verdade, use o <a href="https://ollama.com">Ollama</a> (
          <code>ollama pull gemma3:4b</code>) ou sua assinatura do Claude (
          <code>CONVERSA_LLM_PROVIDER=claude_code</code>).
        </span>
      </div>
    );
  }
  if (status === "degraded") {
    return (
      <div className="banner banner-error" role="alert">
        <AlertTriangle size={16} aria-hidden="true" />
        <span>
          <strong>Modelo indisponível</strong> ({llm.model}): {llm.detail}
          {llm.provider !== "claude_code" && (
            <>
              {" "}
              Rode <code>ollama serve</code> e <code>ollama pull {llm.model}</code>.
            </>
          )}
        </span>
      </div>
    );
  }
  return null;
}
