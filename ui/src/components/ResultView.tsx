import { AlertTriangle, Braces } from "lucide-react";
import { CopyButton } from "@/components/CopyButton";
import { MarkedReport } from "@/components/MarkedReport";
import { MethodBanner } from "@/components/MethodBanner";
import { PlaceCard } from "@/components/PlaceCard";
import { Thinking } from "@/components/Thinking";
import { TimeCard } from "@/components/TimeCard";
import type { Extraction } from "@/types";

export function ResultView({ result }: { result: Extraction }) {
  const { trace, ...stored } = result;
  const json = JSON.stringify(stored, null, 2);
  return (
    <>
      <MethodBanner result={result} />
      <div className="summary">
        <TimeCard result={result} />
        <PlaceCard result={result} />
      </div>
      <MarkedReport result={result} />
      {result.warnings.length > 0 && (
        <div className="card warn-card">
          <h3><AlertTriangle size={18} /> מה נזרק או עורר ספק</h3>
          <ul dir="ltr">{result.warnings.map((w) => <li key={w}>{w}</li>)}</ul>
        </div>
      )}
      {trace && <Thinking result={result} trace={trace} />}
      <details className="card fold">
        <summary><Braces size={16} /> ה-JSON שהשירות מחזיר (ונשמר בטבלה בחילוץ אמיתי)</summary>
        <div className="fold-actions"><CopyButton text={json} label="העתק JSON" /></div>
        <pre dir="ltr">{json}</pre>
      </details>
    </>
  );
}
