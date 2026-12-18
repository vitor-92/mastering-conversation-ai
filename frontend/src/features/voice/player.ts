import { flush, takeSentences } from "./sentences";

/** Turns text into audio. The server's neural voice when available. */
export type Synthesize = (text: string, signal: AbortSignal) => Promise<Blob>;

/**
 * Speaks a reply while it is still streaming: complete sentences are sent to
 * the synthesiser as soon as they appear (requests run ahead of playback),
 * and audio plays back in order.
 *
 * Without a synthesiser it falls back to the browser's built-in voices.
 */
export class VoicePlayer {
  private text = "";
  private consumed = 0;
  private queue: Promise<Blob | null>[] = [];
  private looping = false;
  private controller = new AbortController();
  private audio: HTMLAudioElement | null = null;

  constructor(
    private readonly synthesize: Synthesize | null,
    private readonly onSpeaking: (speaking: boolean) => void = () => {},
    private readonly lang = "en-US",
  ) {}

  /** The reply so far (cumulative). Voices every newly completed sentence. */
  feed(textSoFar: string): void {
    this.text = textSoFar;
    const { chunks, consumed } = takeSentences(textSoFar.slice(this.consumed));
    this.consumed += consumed;
    chunks.forEach((c) => this.enqueue(c));
  }

  /** The stream ended: voice whatever is left. */
  finish(finalText: string = this.text): void {
    flush(finalText.slice(this.consumed)).forEach((c) => this.enqueue(c));
    this.text = "";
    this.consumed = 0;
  }

  /** Speak a whole text, interrupting anything playing. */
  say(text: string): void {
    this.stop();
    this.finish(text);
  }

  stop(): void {
    this.controller.abort();
    this.controller = new AbortController();
    this.queue = [];
    this.text = "";
    this.consumed = 0;
    if (this.audio) {
      this.audio.pause();
      this.audio = null;
    }
    if (!this.synthesize && canUseBrowserVoice()) window.speechSynthesis.cancel();
    this.onSpeaking(false);
  }

  private enqueue(chunk: string): void {
    if (!this.synthesize) {
      this.speakWithBrowser(chunk);
      return;
    }
    const signal = this.controller.signal;
    this.queue.push(this.synthesize(chunk, signal).catch(() => null));
    if (!this.looping) void this.playLoop(signal);
  }

  private async playLoop(signal: AbortSignal): Promise<void> {
    this.looping = true;
    this.onSpeaking(true);
    try {
      while (this.queue.length > 0 && !signal.aborted) {
        const blob = await this.queue.shift();
        if (blob && !signal.aborted) await this.play(blob, signal);
      }
    } finally {
      this.looping = false;
      if (!signal.aborted) this.onSpeaking(false);
    }
  }

  private play(blob: Blob, signal: AbortSignal): Promise<void> {
    return new Promise((resolve) => {
      const url = URL.createObjectURL(blob);
      const audio = new Audio(url);
      this.audio = audio;
      const done = () => {
        URL.revokeObjectURL(url);
        signal.removeEventListener("abort", done);
        resolve();
      };
      audio.addEventListener("ended", done, { once: true });
      audio.addEventListener("error", done, { once: true });
      signal.addEventListener("abort", done, { once: true });
      audio.play().catch(done); // autoplay refused: skip this chunk
    });
  }

  private speakWithBrowser(chunk: string): void {
    if (!canUseBrowserVoice()) return;
    const utterance = new SpeechSynthesisUtterance(chunk);
    utterance.lang = this.lang;
    const voices = window.speechSynthesis.getVoices();
    const voice =
      voices.find((v) => v.lang === this.lang && /natural|neural|online/i.test(v.name)) ??
      voices.find((v) => v.lang === this.lang);
    if (voice) utterance.voice = voice;
    utterance.onstart = () => this.onSpeaking(true);
    utterance.onend = () => {
      if (!window.speechSynthesis.speaking) this.onSpeaking(false);
    };
    window.speechSynthesis.speak(utterance);
  }
}

export function canUseBrowserVoice(): boolean {
  return typeof window !== "undefined" && "speechSynthesis" in window;
}
