import { highlight } from "@/lib/highlight";
import type { Extraction } from "@/types";

/** The report as sent, with the words the answer came from marked. */
export function MarkedReport({ result }: { result: Extraction }) {
  const pieces = highlight(result.content, [
    { text: result.time.expression, kind: "time" },
    ...result.location.coordinates.map((c) => ({ text: c.raw, kind: "coordinate" as const })),
    { text: result.location.location_text, kind: "place" },
  ]);
  return (
    <div className="card">
      <div className="card-head">
        <h3>הדיווח, עם מה שנקרא ממנו</h3>
        <div className="legend">
          <mark className="mark-time">זמן</mark>
          <mark className="mark-coordinate">נ״צ</mark>
          <mark className="mark-place">מקום</mark>
        </div>
      </div>
      <p className="report-text">
        {pieces.map((p, i) => p.kind
          // A coordinate is Latin digits and marks: isolated left-to-right so
          // 33°16'48"N does not get reordered inside the Hebrew sentence.
          ? <mark key={i} className={`mark-${p.kind}`} dir={p.kind === "coordinate" ? "ltr" : undefined}>{p.text}</mark>
          : <span key={i}>{p.text}</span>)}
      </p>
    </div>
  );
}
