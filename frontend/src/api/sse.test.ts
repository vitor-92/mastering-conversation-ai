import { SseParser } from "./sse";

const token = (text: string) => `data: ${JSON.stringify({ type: "token", text })}\n\n`;

describe("SseParser", () => {
  it("parses several events delivered in one chunk", () => {
    const parser = new SseParser();
    const events = parser.push(
      token("Hi") + token(" there") + 'data: {"type":"done","timings_ms":{}}\n\n',
    );
    expect(events.map((e) => e.type)).toEqual(["token", "token", "done"]);
  });

  it("reassembles an event split across chunks, even mid-line", () => {
    const raw = token("Hello world");
    const parser = new SseParser();
    const out = [raw.slice(0, 7), raw.slice(7, 20), raw.slice(20, raw.length - 1), "\n"].flatMap(
      (chunk) => parser.push(chunk),
    );
    expect(out).toEqual([{ type: "token", text: "Hello world" }]);
  });

  it("returns nothing until the blank line that ends an event", () => {
    const parser = new SseParser();
    expect(parser.push('data: {"type":"token","text":"a"}\n')).toEqual([]);
    expect(parser.push("\n")).toHaveLength(1);
  });

  it("handles CRLF line endings and ignores comments / other fields", () => {
    const parser = new SseParser();
    const events = parser.push(
      ': keep-alive\r\n\r\nevent: x\r\ndata: {"type":"token","text":"a"}\r\n\r\n',
    );
    expect(events).toEqual([{ type: "token", text: "a" }]);
  });

  it("flushes a final event without trailing blank line", () => {
    const parser = new SseParser();
    parser.push('data: {"type":"done","timings_ms":{}}');
    expect(parser.flush()).toEqual([{ type: "done", timings_ms: {} }]);
  });
});
