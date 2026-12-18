import type { Correction, Message, SessionDetail, TurnEvent } from "../../api/types";

export interface TurnError {
  stage: "tutor" | "corrector" | "request";
  detail: string;
}

/** Everything the chat screen renders, rebuilt from streamed turn events. */
export interface ChatState {
  messages: Message[];
  corrections: Record<string, Correction>;
  cardsCreated: Record<string, boolean>;
  errors: Record<string, TurnError[]>;
  timings: Record<string, Record<string, number>>;
  /** Tutor reply being streamed right now. */
  streaming: string;
  /** The learner message of the turn in progress. */
  currentUserId: string | null;
  sending: boolean;
  requestError: string | null;
}

export type ChatAction =
  | { type: "load"; detail: SessionDetail }
  | { type: "send" }
  | { type: "event"; event: TurnEvent }
  | { type: "failed"; detail: string }
  | { type: "finished" };

export const initialChat: ChatState = {
  messages: [],
  corrections: {},
  cardsCreated: {},
  errors: {},
  timings: {},
  streaming: "",
  currentUserId: null,
  sending: false,
  requestError: null,
};

export function chatReducer(state: ChatState, action: ChatAction): ChatState {
  switch (action.type) {
    case "load":
      return {
        ...initialChat,
        messages: action.detail.messages,
        corrections: Object.fromEntries(action.detail.corrections.map((c) => [c.message_id, c])),
      };
    case "send":
      return { ...state, sending: true, requestError: null, streaming: "" };
    case "failed":
      return { ...state, sending: false, streaming: "", requestError: action.detail };
    case "finished":
      return { ...state, sending: false, streaming: "", currentUserId: null };
    case "event":
      return applyEvent(state, action.event);
  }
}

function applyEvent(state: ChatState, event: TurnEvent): ChatState {
  const uid = state.currentUserId;
  switch (event.type) {
    case "user_message":
      return {
        ...state,
        messages: [...state.messages, event.message],
        currentUserId: event.message.id,
      };
    case "token":
      return { ...state, streaming: state.streaming + event.text };
    case "assistant_message":
      return { ...state, messages: [...state.messages, event.message], streaming: "" };
    case "correction":
      return {
        ...state,
        corrections: { ...state.corrections, [event.correction.message_id]: event.correction },
        cardsCreated: { ...state.cardsCreated, [event.correction.message_id]: event.card_created },
      };
    case "error":
      if (!uid) return state;
      return {
        ...state,
        errors: { ...state.errors, [uid]: [...(state.errors[uid] ?? []), event] },
      };
    case "done":
      return {
        ...state,
        timings: uid ? { ...state.timings, [uid]: event.timings_ms } : state.timings,
        sending: false,
        streaming: "",
        currentUserId: null,
      };
  }
}
