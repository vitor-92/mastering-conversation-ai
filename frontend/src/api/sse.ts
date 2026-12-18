import { readError } from "./client";
import type { TurnEvent } from "./types";

/**
 * Incremental parser for a `text/event-stream` body.
 *
 * Network chunks do not respect line or event boundaries: one chunk may hold
 * half a line, another three events. The parser buffers until a blank line
 * ends an event, then joins its `data:` lines and JSON-decodes them.
 */
export class SseParser {
  private buffer = "";

  push(chunk: string): TurnEvent[] {
    this.buffer += chunk.replace(/\r\n?/g, "\n");
    const events: TurnEvent[] = [];
    let boundary: number;
    while ((boundary = this.buffer.indexOf("\n\n")) !== -1) {
      const block = this.buffer.slice(0, boundary);
      this.buffer = this.buffer.slice(boundary + 2);
      const event = parseBlock(block);
      if (event) events.push(event);
    }
    return events;
  }

  /** Parse whatever is left when the stream closes without a final blank line. */
  flush(): TurnEvent[] {
    const rest = this.buffer;
    this.buffer = "";
    const event = rest.trim() ? parseBlock(rest) : null;
    return event ? [event] : [];
  }
}

function parseBlock(block: string): TurnEvent | null {
  const data = block
    .split("\n")
    .filter((line) => line.startsWith("data:"))
    .map((line) => line.slice(5).replace(/^ /, ""))
    .join("\n");
  if (!data) return null;
  return JSON.parse(data) as TurnEvent;
}

/** Send one learner message and dispatch every streamed event of the turn. */
export async function streamTurn(
  sessionId: string,
  content: string,
  onEvent: (event: TurnEvent) => void,
  signal?: AbortSignal,
): Promise<void> {
  const response = await fetch(`/api/sessions/${encodeURIComponent(sessionId)}/messages`, {
    method: "POST",
    headers: { "Content-Type": "application/json", Accept: "text/event-stream" },
    body: JSON.stringify({ content }),
    signal,
  });
  if (!response.ok) throw await readError(response);
  if (!response.body) throw new Error("A resposta não tem corpo para streaming.");

  const reader = response.body.pipeThrough(new TextDecoderStream()).getReader();
  const parser = new SseParser();
  for (;;) {
    const { value, done } = await reader.read();
    if (done) break;
    parser.push(value).forEach(onEvent);
  }
  parser.flush().forEach(onEvent);
}
