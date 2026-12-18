import type { Message } from "../../api/types";
import { chatReducer, initialChat } from "./turnReducer";

const msg = (id: string, role: Message["role"], content: string): Message => ({
  id,
  session_id: "s",
  role,
  content,
  created_at: "2026-01-01T00:00:00Z",
});

describe("chatReducer", () => {
  it("builds a full turn from streamed events", () => {
    let s = chatReducer(initialChat, { type: "send" });
    s = chatReducer(s, {
      type: "event",
      event: { type: "user_message", message: msg("u1", "user", "hi") },
    });
    s = chatReducer(s, { type: "event", event: { type: "token", text: "Hel" } });
    s = chatReducer(s, { type: "event", event: { type: "token", text: "lo!" } });
    expect(s.streaming).toBe("Hello!");

    s = chatReducer(s, {
      type: "event",
      event: { type: "assistant_message", message: msg("a1", "assistant", "Hello!") },
    });
    expect(s.streaming).toBe("");
    s = chatReducer(s, {
      type: "event",
      event: {
        type: "correction",
        card_created: false,
        correction: {
          message_id: "u1",
          is_correct: true,
          corrected_text: "hi",
          issues: [],
          tip: null,
        },
      },
    });
    s = chatReducer(s, {
      type: "event",
      event: { type: "done", timings_ms: { tutor_total: 900 } },
    });

    expect(s.messages.map((m) => m.id)).toEqual(["u1", "a1"]);
    expect(s.corrections.u1?.is_correct).toBe(true);
    expect(s.timings.u1).toEqual({ tutor_total: 900 });
    expect(s.sending).toBe(false);
  });

  it("attaches stage errors to the learner message of the turn", () => {
    let s = chatReducer(initialChat, {
      type: "event",
      event: { type: "user_message", message: msg("u1", "user", "hi") },
    });
    s = chatReducer(s, {
      type: "event",
      event: { type: "error", stage: "tutor", detail: "offline" },
    });
    expect(s.errors.u1).toEqual([{ type: "error", stage: "tutor", detail: "offline" }]);
  });
});
