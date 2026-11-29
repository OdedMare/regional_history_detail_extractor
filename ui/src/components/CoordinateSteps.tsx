import { Check, X } from "lucide-react";
import { GRID, ORDER } from "@/lib/labels";
import type { CoordinateStep } from "@/types";

export function CoordinateSteps({ steps }: { steps: CoordinateStep[] }) {
  if (steps.length === 0) {
    return <p className="muted">לא נמצא נ״צ בסריקת הטקסט, וגם המודל לא החזיר נ״צ.</p>;
  }
  return (
    <ul className="coord-steps">
      {steps.map((step, i) => (
        <li key={i} className={step.kept ? "is-kept" : "is-dropped"}>
          <div className="coord-step-head">
            <span className="badge">{step.source === "text" ? "סריקת הטקסט" : "המודל"}</span>
            <code dir="ltr">{step.raw}</code>
            <span className={`badge tone-${step.kept ? "good" : "bad"}`}>
              {step.kept ? <><Check size={13} /> נשמר</> : <><X size={13} /> נזרק</>}
            </span>
          </div>
          <p>{step.note}</p>
          {step.readings.length > 0 && <Readings step={step} />}
        </li>
      ))}
    </ul>
  );
}

function Readings({ step }: { step: CoordinateStep }) {
  const chosen = step.kept ? step.readings.findIndex((r) => r.in_region) : -1;
  return (
    <div className="table-wrap">
      <table className="readings">
        <caption>כל הקריאות שנוסו</caption>
        <thead>
          <tr><th>סדר</th><th>רשת</th><th>קו רוחב, אורך</th><th>באזור?</th></tr>
        </thead>
        <tbody>
          {step.readings.map((r, i) => (
            <tr key={i} className={i === chosen ? "is-chosen" : ""}>
              <td>{ORDER[r.order]}</td>
              <td>{GRID[r.grid] ?? r.grid}</td>
              <td dir="ltr">{r.lat.toFixed(4)}, {r.lon.toFixed(4)}</td>
              <td>{r.in_region ? (i === chosen ? "כן, נבחר" : "כן") : "לא"}</td>
            </tr>
          ))}
        </tbody>
      </table>
    </div>
  );
}
