import { Cpu, Zap } from "lucide-react";
import { REASON } from "@/lib/labels";
import type { Extraction } from "@/types";

/** Which path settled the report, and why the model was (or would be) needed. */
export function MethodBanner({ result }: { result: Extraction }) {
  const reasons = result.escalated_because.filter((r) => r.code !== "forced");
  if (result.needs_model) {
    return (
      <div className="card method is-warn" role="status">
        <p><Zap size={18} /> <b>חולץ בחוקים בלבד, אבל הדיווח צריך מודל</b></p>
        <Reasons reasons={reasons} />
        <p className="muted small">במצב &quot;חוקים בלבד&quot; דיווח כזה לא נכתב לטבלה ונשאר ממתין.</p>
      </div>
    );
  }
  if (result.method === "rules") {
    return (
      <div className="card method is-rules" role="status">
        <p><Zap size={18} /> <b>חולץ בחוקים, בלי מודל.</b> <span className="muted">מהיר וחינמי. שם המקום במילים לא מחולץ בדרך הזו.</span></p>
      </div>
    );
  }
  return (
    <div className="card method is-model" role="status">
      <p><Cpu size={18} /> <b>חולץ במודל</b> <span>{reasons.length ? "כי החוקים לא הספיקו:" : "(התבקש מודל)"}</span></p>
      <Reasons reasons={reasons} />
    </div>
  );
}

function Reasons({ reasons }: { reasons: Extraction["escalated_because"] }) {
  if (!reasons.length) return null;
  return (
    <ul className="reasons">
      {reasons.map((r, i) => (
        <li key={i}><span className="badge">{REASON[r.code] ?? r.code}</span> <q>{r.evidence}</q></li>
      ))}
    </ul>
  );
}
