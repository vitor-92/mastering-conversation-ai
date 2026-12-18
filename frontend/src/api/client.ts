import type {
  CEFRLevel,
  ErrorCategory,
  Grade,
  HealthResponse,
  Lesson,
  LessonMeta,
  ProgressResponse,
  ReviewCard,
  Scenario,
  SessionDetail,
  SessionListItem,
  SessionSummary,
  SpeechInfo,
  SynthesisRequest,
  TranscriptOut,
} from "./types";

export class ApiError extends Error {
  constructor(
    readonly status: number,
    readonly detail: string,
  ) {
    super(`HTTP ${status}: ${detail}`);
    this.name = "ApiError";
  }
}

export async function readError(response: Response): Promise<ApiError> {
  let detail = response.statusText;
  try {
    const body: unknown = await response.json();
    if (body && typeof body === "object" && "detail" in body) {
      const d = (body as { detail: unknown }).detail;
      detail = typeof d === "string" ? d : JSON.stringify(d);
    }
  } catch {
    // body was not JSON; keep statusText
  }
  return new ApiError(response.status, detail);
}

async function request<T>(path: string, init?: RequestInit): Promise<T> {
  const response = await fetch(`/api${path}`, {
    ...init,
    headers: { "Content-Type": "application/json", ...init?.headers },
  });
  if (!response.ok) throw await readError(response);
  return (await response.json()) as T;
}

const post = <T>(path: string, body?: unknown) =>
  request<T>(path, { method: "POST", body: body === undefined ? undefined : JSON.stringify(body) });

export const api = {
  health: () => request<HealthResponse>("/health"),
  scenarios: () => request<Scenario[]>("/scenarios"),
  lessons: () => request<LessonMeta[]>("/lessons"),
  lesson: (id: string) => request<Lesson>(`/lessons/${encodeURIComponent(id)}`),
  errorCategories: () => request<ErrorCategory[]>("/error-categories"),
  sessions: () => request<SessionListItem[]>("/sessions"),
  session: (id: string) => request<SessionDetail>(`/sessions/${encodeURIComponent(id)}`),
  startSession: (scenarioId: string, level?: CEFRLevel) =>
    post<SessionDetail>("/sessions", { scenario_id: scenarioId, level: level ?? null }),
  endSession: (id: string) => post<SessionSummary>(`/sessions/${encodeURIComponent(id)}/end`),
  dueReviews: () => request<ReviewCard[]>("/reviews/due"),
  grade: (cardId: string, grade: Grade) =>
    post<ReviewCard>(`/reviews/${encodeURIComponent(cardId)}/grade`, { grade }),
  progress: () => request<ProgressResponse>("/progress"),
  speech: () => request<SpeechInfo>("/speech"),

  /** Upload one recorded utterance; the server decodes any browser format. */
  async transcribe(audio: Blob, signal?: AbortSignal): Promise<TranscriptOut> {
    const form = new FormData();
    form.append("audio", audio, `recording.${extensionFor(audio.type)}`);
    const response = await fetch("/api/speech/transcriptions", {
      method: "POST",
      body: form,
      signal,
    });
    if (!response.ok) throw await readError(response);
    return (await response.json()) as TranscriptOut;
  },

  /** Text to a WAV blob, with the server's neural voice. */
  async synthesize(body: SynthesisRequest, signal?: AbortSignal): Promise<Blob> {
    const response = await fetch("/api/speech/synthesis", {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify(body),
      signal,
    });
    if (!response.ok) throw await readError(response);
    return await response.blob();
  },
};

function extensionFor(mime: string): string {
  if (mime.includes("ogg")) return "ogg";
  if (mime.includes("mp4") || mime.includes("aac")) return "m4a";
  if (mime.includes("wav")) return "wav";
  return "webm";
}
