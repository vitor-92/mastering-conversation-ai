import { createContext, useCallback, useContext, useMemo, useState, type ReactNode } from "react";
import type { SpeechInfo } from "../api/types";

/** Learner preferences, kept in this browser only. */
export interface Preferences {
  /** Voice id; null = the server's default for the target language. */
  voice: string | null;
  speed: number;
  /** Read tutor replies aloud as they arrive. */
  autoPlay: boolean;
  /** Send a transcribed recording at once (otherwise it lands in the text box). */
  autoSend: boolean;
}

export const DEFAULT_PREFERENCES: Preferences = {
  voice: null,
  speed: 1,
  autoPlay: true,
  autoSend: true,
};

const STORAGE_KEY = "conversa.preferences.v1";

export function loadPreferences(
  storage: Storage | undefined = globalThis.localStorage,
): Preferences {
  try {
    const raw = storage?.getItem(STORAGE_KEY);
    if (!raw) return DEFAULT_PREFERENCES;
    const parsed = JSON.parse(raw) as Partial<Preferences>;
    return {
      voice: typeof parsed.voice === "string" ? parsed.voice : null,
      speed: typeof parsed.speed === "number" ? Math.min(1.5, Math.max(0.5, parsed.speed)) : 1,
      autoPlay: parsed.autoPlay ?? DEFAULT_PREFERENCES.autoPlay,
      autoSend: parsed.autoSend ?? DEFAULT_PREFERENCES.autoSend,
    };
  } catch {
    return DEFAULT_PREFERENCES;
  }
}

interface PreferencesValue {
  preferences: Preferences;
  update: (patch: Partial<Preferences>) => void;
  /** What the server's speech stack offers; null while loading or if unreachable. */
  speech: SpeechInfo | null;
}

const PreferencesContext = createContext<PreferencesValue>({
  preferences: DEFAULT_PREFERENCES,
  update: () => {},
  speech: null,
});

export function PreferencesProvider({
  speech,
  children,
}: {
  speech: SpeechInfo | null;
  children: ReactNode;
}) {
  const [preferences, setPreferences] = useState(() => loadPreferences());
  const update = useCallback((patch: Partial<Preferences>) => {
    setPreferences((current) => {
      const next = { ...current, ...patch };
      try {
        localStorage.setItem(STORAGE_KEY, JSON.stringify(next));
      } catch {
        // private mode / storage full: keep the in-memory value
      }
      return next;
    });
  }, []);
  const value = useMemo(() => ({ preferences, update, speech }), [preferences, update, speech]);
  return <PreferencesContext.Provider value={value}>{children}</PreferencesContext.Provider>;
}

export const usePreferences = () => useContext(PreferencesContext);

/** The voice to request: the learner's choice if the server still offers it. */
export function effectiveVoice(preferences: Preferences, speech: SpeechInfo | null): string | null {
  if (!speech) return null;
  if (preferences.voice && speech.voices.some((v) => v.id === preferences.voice)) {
    return preferences.voice;
  }
  return speech.default_voice;
}
