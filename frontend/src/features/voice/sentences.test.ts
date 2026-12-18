import { describe, expect, it } from "vitest";
import { flush, takeSentences } from "./sentences";

describe("takeSentences", () => {
  it("returns only sentences followed by whitespace", () => {
    const text = "Nice to meet you, Ana! Where are you from? I'm from";
    const { chunks, consumed } = takeSentences(text);
    expect(chunks).toEqual(["Nice to meet you, Ana!", "Where are you from?"]);
    expect(text.slice(consumed).trim()).toBe("I'm from");
  });

  it("waits while the last sentence may still grow", () => {
    expect(takeSentences("That costs 3.").chunks).toEqual([]);
    expect(takeSentences("That costs 3.50 dollars in total. And").chunks).toEqual([
      "That costs 3.50 dollars in total.",
    ]);
  });

  it("merges very short sentences with the next one", () => {
    const { chunks } = takeSentences("Oh! Sure. I can help you with that. ");
    expect(chunks).toEqual(["Oh! Sure. I can help you with that."]);
  });

  it("does not split after common abbreviations", () => {
    const { chunks } = takeSentences("You should talk to Mr. Smith about the room. ");
    expect(chunks).toEqual(["You should talk to Mr. Smith about the room."]);
  });

  it("is incremental: feeding the unconsumed rest gives the next chunks", () => {
    const text = "Great choice, one large latte. Do you want anything to eat? ";
    const first = takeSentences(text.slice(0, 35));
    expect(first.chunks).toEqual(["Great choice, one large latte."]);
    const second = takeSentences(text.slice(first.consumed));
    expect(second.chunks).toEqual(["Do you want anything to eat?"]);
  });
});

describe("flush", () => {
  it("releases the tail when the stream ends", () => {
    expect(flush("Sure. What size would you like")).toEqual(["Sure. What size would you like"]);
    expect(flush("")).toEqual([]);
  });
});
