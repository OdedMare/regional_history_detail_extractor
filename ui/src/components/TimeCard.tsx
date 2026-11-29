import { Clock } from "lucide-react";
import { formatLocal, PRECISION, SOURCE } from "@/lib/labels";
import type { Extraction } from "@/types";

export function TimeCard({ result }: { result: Extraction }) {
  const { time } = result;
  const when = formatLocal(time.value);
  const source = SOURCE[time.source] ?? { label: time.source, tone: "info" };
  return (
    <article className="card fact">
      <h3><Clock size={18} /> מתי</h3>
      {when ? (
        <p className="fact-main">
          <span className="fact-big">{when.time || "—"}</span>
          <span className="fact-sub">{when.date}</span>
        </p>
      ) : <p className="fact-main"><span className="fact-big">לא ידוע</span></p>}
      <div className="badges">
        <span className={`badge tone-${source.tone}`}>{source.label}</span>
        <span className="badge">{PRECISION[time.precision] ?? time.precision}</span>
      </div>
      {time.expression && <p className="quote">מתוך: <mark className="mark-time">{time.expression}</mark></p>}
      {time.source === "insert_time" && (
        <p className="muted small">לא נמצא בדיווח זמן שאפשר לסמוך עליו, לכן זמן האירוע הוא זמן הקליטה.</p>
      )}
    </article>
  );
}
