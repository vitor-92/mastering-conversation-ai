import { useEffect, useMemo, useState } from "react";
import { api } from "../../api/client";
import { effectiveVoice, usePreferences } from "../../lib/preferences";
import { VoicePlayer } from "./player";

/**
 * A VoicePlayer bound to the learner's voice preferences. Uses the server's
 * neural voice when it is available and the browser's voices otherwise.
 */
export function useVoice() {
  const { preferences, speech } = usePreferences();
  const [speaking, setSpeaking] = useState(false);
  const voice = effectiveVoice(preferences, speech);
  const serverVoice = Boolean(speech?.tts_model && voice);
  const { speed } = preferences;

  const player = useMemo(
    () =>
      new VoicePlayer(
        serverVoice ? (text, signal) => api.synthesize({ text, voice, speed }, signal) : null,
        setSpeaking,
      ),
    [serverVoice, voice, speed],
  );

  useEffect(() => () => player.stop(), [player]);

  return { player, speaking, serverVoice };
}
