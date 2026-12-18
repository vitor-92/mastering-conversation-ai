import { describe, expect, it } from "vitest";
import type { SpeechInfo } from "../api/types";
import { DEFAULT_PREFERENCES, effectiveVoice, loadPreferences } from "./preferences";

function storage(value: string | null): Storage {
  return { getItem: () => value } as unknown as Storage;
}

const speech: SpeechInfo = {
  language: "en",
  stt_model: "faster-whisper:small.en",
  tts_model: "kokoro:kokoro-v1.0.int8",
  voices: [
    { id: "af_heart", name: "Heart", accent: "en-US", gender: "female" },
    { id: "bm_george", name: "George", accent: "en-GB", gender: "male" },
  ],
  default_voice: "af_heart",
  detail: "ok",
};

describe("loadPreferences", () => {
  it("falls back to defaults on missing or broken storage", () => {
    expect(loadPreferences(storage(null))).toEqual(DEFAULT_PREFERENCES);
    expect(loadPreferences(storage("{not json"))).toEqual(DEFAULT_PREFERENCES);
  });

  it("keeps valid values and clamps the speed", () => {
    const loaded = loadPreferences(
      storage(JSON.stringify({ voice: "bm_george", speed: 9, autoSend: false })),
    );
    expect(loaded).toEqual({ voice: "bm_george", speed: 1.5, autoPlay: true, autoSend: false });
  });
});

describe("effectiveVoice", () => {
  it("uses the chosen voice only while the server still offers it", () => {
    expect(effectiveVoice({ ...DEFAULT_PREFERENCES, voice: "bm_george" }, speech)).toBe(
      "bm_george",
    );
    expect(effectiveVoice({ ...DEFAULT_PREFERENCES, voice: "gone" }, speech)).toBe("af_heart");
    expect(effectiveVoice(DEFAULT_PREFERENCES, null)).toBeNull();
  });
});
