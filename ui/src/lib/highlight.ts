// The report split into plain and marked pieces, so the screen can show
// which words the time and the place were read from. Pure.

export type MarkKind = "time" | "coordinate" | "place";

export interface Piece {
  text: string;
  kind: MarkKind | null;
}

export function highlight(content: string, marks: { text: string | null; kind: MarkKind }[]): Piece[] {
  const spans: { start: number; end: number; kind: MarkKind }[] = [];
  for (const mark of marks) {
    const needle = mark.text?.trim();
    if (!needle) continue;
    let from = 0;
    for (;;) {
      const start = content.indexOf(needle, from);
      if (start < 0) break;
      const end = start + needle.length;
      if (!spans.some((s) => start < s.end && s.start < end)) spans.push({ start, end, kind: mark.kind });
      from = end;
    }
  }
  spans.sort((a, b) => a.start - b.start);
  const pieces: Piece[] = [];
  let at = 0;
  for (const span of spans) {
    if (span.start > at) pieces.push({ text: content.slice(at, span.start), kind: null });
    pieces.push({ text: content.slice(span.start, span.end), kind: span.kind });
    at = span.end;
  }
  if (at < content.length) pieces.push({ text: content.slice(at), kind: null });
  return pieces;
}
