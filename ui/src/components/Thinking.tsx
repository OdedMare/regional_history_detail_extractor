import { Brain } from "lucide-react";
import { CoordinateSteps } from "@/components/CoordinateSteps";
import { RUNG, stepTone } from "@/lib/labels";
import type { Extraction, Trace } from "@/types";

/** How the answer was reached: the anchor, what the model said, then what
 *  the code checked, in the order it happened. */
export function Thinking({ result, trace }: { result: Extraction; trace: Trace }) {
  const call = trace.model;
  return (
    <section className="card thinking">
      <h3><Brain size={18} /> תהליך המחשבה</h3>
      <ol className="timeline">
        <li>
          <h4>העוגן</h4>
          <p>המודל קיבל את זמן הקליטה, וממנו נמדד כל ביטוי יחסי:</p>
          <code className="block" dir="ltr">{trace.anchor}</code>
        </li>
        <li>
          <h4>מה המודל הבין</h4>
          {result.reasoning
            ? <blockquote>{result.reasoning}</blockquote>
            : <p className="muted">המודל לא כתב הסבר.</p>}
          <div className="badges">
            <span className="badge">{call.model}</span>
            <span className="badge" title={call.rung}>{RUNG[call.rung] ?? call.rung}</span>
            <span className="badge" dir="ltr">{call.prompt_tokens} → {call.completion_tokens} tokens</span>
            <span className="badge">{call.seconds.toFixed(1)} שנ׳</span>
            {call.attempts > 1 && <span className="badge tone-warn">נדרש ניסיון שני (JSON לא תקין)</span>}
          </div>
          {call.reasoning_content && (
            <details className="inner-fold">
              <summary>המחשבות הפנימיות של המודל</summary>
              <pre>{call.reasoning_content}</pre>
            </details>
          )}
          <details className="inner-fold">
            <summary>התשובה הגולמית, לפני בדיקה</summary>
            <pre dir="ltr">{JSON.stringify(call.reply, null, 2)}</pre>
          </details>
        </li>
        <li>
          <h4>בדיקת הזמן</h4>
          <ul className="steps">
            {trace.time_steps.map((step, i) => (
              <li key={i} className={`step tone-${stepTone(step) ?? "plain"}`}>{step}</li>
            ))}
          </ul>
        </li>
        <li>
          <h4>בדיקת הנ״צ</h4>
          <CoordinateSteps steps={trace.coordinate_steps} />
        </li>
      </ol>
      <details className="inner-fold">
        <summary>הפרומפט שנשלח למודל</summary>
        <pre>{trace.user_turn}</pre>
        <pre className="system">{trace.system_prompt}</pre>
      </details>
    </section>
  );
}
