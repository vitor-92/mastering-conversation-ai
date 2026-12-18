/**
 * Split streaming text into speakable chunks, so the tutor starts talking
 * after its first sentence instead of after the whole reply.
 */

const ABBREVIATIONS = new Set([
  "mr",
  "mrs",
  "ms",
  "dr",
  "st",
  "vs",
  "etc",
  "e.g",
  "i.e",
  "jr",
  "sr",
]);
/** Chunks shorter than this ("Oh!", "Sure.") are merged with the next one. */
export const MIN_CHUNK = 18;

export interface Split {
  /** Complete chunks, ready to be voiced. */
  chunks: string[];
  /** How many characters of the input the chunks consumed. */
  consumed: number;
}

/**
 * Take the complete sentences at the start of `text`. A sentence is complete
 * when its end mark is followed by whitespace: in a stream, "3." may still
 * become "3.5", so the last sentence is only released by `flush`.
 */
export function takeSentences(text: string): Split {
  const chunks: string[] = [];
  const end = /[.!?…]+["')\]]*(?=\s)/g;
  let consumed = 0; // end of the last emitted chunk
  let sentenceStart = 0; // start of the sentence being scanned
  let match: RegExpExecArray | null;
  while ((match = end.exec(text)) !== null) {
    const stop = match.index + match[0].length;
    if (isAbbreviation(text.slice(sentenceStart, stop))) continue;
    sentenceStart = stop;
    // Short sentences wait for the next one ("Oh! I see what you mean.").
    const chunk = text.slice(consumed, stop).trim();
    if (chunk.length >= MIN_CHUNK) {
      chunks.push(chunk);
      consumed = stop;
    }
  }
  return { chunks, consumed };
}

/** Everything left once the stream has ended. */
export function flush(rest: string): string[] {
  const { chunks, consumed } = takeSentences(rest);
  const tail = rest.slice(consumed).trim();
  return tail ? [...chunks, tail] : chunks;
}

function isAbbreviation(sentence: string): boolean {
  const lastWord = sentence.trim().split(/\s+/).pop() ?? "";
  return ABBREVIATIONS.has(lastWord.replace(/\.+$/, "").toLowerCase());
}
