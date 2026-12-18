import { useCallback, useEffect, useRef, useState } from "react";

export type RecorderStatus = "idle" | "starting" | "recording";

const MIME_TYPES = ["audio/webm;codecs=opus", "audio/webm", "audio/ogg;codecs=opus", "audio/mp4"];

export const canRecord =
  typeof navigator !== "undefined" &&
  !!navigator.mediaDevices?.getUserMedia &&
  typeof MediaRecorder !== "undefined";

/**
 * Microphone recording with MediaRecorder. Exposes the input level (0–1) so
 * the UI can show that the learner is being heard.
 */
export function useRecorder(maxSeconds = 60, onLimit?: () => void) {
  const [status, setStatus] = useState<RecorderStatus>("idle");
  const [elapsed, setElapsed] = useState(0);
  const [level, setLevel] = useState(0);
  const [error, setError] = useState<string | null>(null);

  const recorder = useRef<MediaRecorder | null>(null);
  const chunks = useRef<Blob[]>([]);
  const stream = useRef<MediaStream | null>(null);
  const audioContext = useRef<AudioContext | null>(null);
  const frame = useRef<number>(0);
  const timer = useRef<number>(0);
  const resolveStop = useRef<((blob: Blob | null) => void) | null>(null);
  const onLimitRef = useRef(onLimit);
  useEffect(() => {
    onLimitRef.current = onLimit;
  }, [onLimit]);

  const cleanup = useCallback(() => {
    cancelAnimationFrame(frame.current);
    window.clearInterval(timer.current);
    stream.current?.getTracks().forEach((t) => t.stop());
    stream.current = null;
    void audioContext.current?.close().catch(() => {});
    audioContext.current = null;
    recorder.current = null;
    setLevel(0);
    setElapsed(0);
    setStatus("idle");
  }, []);

  useEffect(() => cleanup, [cleanup]);

  const start = useCallback(async () => {
    if (!canRecord || recorder.current) return;
    setError(null);
    setStatus("starting");
    try {
      const media = await navigator.mediaDevices.getUserMedia({
        audio: { echoCancellation: true, noiseSuppression: true, autoGainControl: true },
      });
      stream.current = media;
      const mimeType = MIME_TYPES.find((t) => MediaRecorder.isTypeSupported(t));
      const rec = new MediaRecorder(media, mimeType ? { mimeType } : undefined);
      chunks.current = [];
      rec.ondataavailable = (e) => {
        if (e.data.size > 0) chunks.current.push(e.data);
      };
      rec.onstop = () => {
        const blob = chunks.current.length
          ? new Blob(chunks.current, { type: rec.mimeType || mimeType || "audio/webm" })
          : null;
        resolveStop.current?.(blob);
        resolveStop.current = null;
        cleanup();
      };
      rec.start(250);
      recorder.current = rec;
      meter(media);
      const began = performance.now();
      timer.current = window.setInterval(() => {
        const s = (performance.now() - began) / 1000;
        setElapsed(s);
        if (s >= maxSeconds) onLimitRef.current?.();
      }, 200);
      setStatus("recording");
    } catch (e) {
      cleanup();
      setError(
        e instanceof DOMException && e.name === "NotAllowedError"
          ? "Permita o uso do microfone no navegador para conversar por voz."
          : "Não foi possível acessar o microfone.",
      );
    }
  }, [cleanup, maxSeconds]);

  /** Stop and return the recording (null if nothing was captured). */
  const stop = useCallback((): Promise<Blob | null> => {
    const rec = recorder.current;
    if (!rec || rec.state === "inactive") return Promise.resolve(null);
    return new Promise((resolve) => {
      resolveStop.current = resolve;
      rec.stop();
    });
  }, []);

  const cancel = useCallback(() => {
    resolveStop.current = null;
    const rec = recorder.current;
    if (rec && rec.state !== "inactive") {
      rec.onstop = () => cleanup();
      rec.stop();
    } else cleanup();
  }, [cleanup]);

  function meter(media: MediaStream) {
    try {
      const ctx = new AudioContext();
      audioContext.current = ctx;
      const analyser = ctx.createAnalyser();
      analyser.fftSize = 512;
      ctx.createMediaStreamSource(media).connect(analyser);
      const data = new Uint8Array(analyser.fftSize);
      const tick = () => {
        analyser.getByteTimeDomainData(data);
        let sum = 0;
        for (const v of data) sum += ((v - 128) / 128) ** 2;
        setLevel(Math.min(1, Math.sqrt(sum / data.length) * 4));
        frame.current = requestAnimationFrame(tick);
      };
      tick();
    } catch {
      // the level meter is decoration; recording works without it
    }
  }

  return { status, elapsed, level, error, start, stop, cancel };
}
