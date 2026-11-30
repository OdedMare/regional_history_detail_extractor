"use client";

import { MODE } from "@/lib/labels";
import type { Mode } from "@/types";

const MODES: Mode[] = ["auto", "rules", "model"];

/** auto / rules / model, as a segmented control. */
export function ModePicker({ value, onChange }: { value: Mode; onChange: (mode: Mode) => void }) {
  return (
    <div className="field">
      <span className="field-label">איך לחלץ</span>
      <div className="segmented" role="radiogroup" aria-label="איך לחלץ">
        {MODES.map((mode) => (
          <button key={mode} type="button" role="radio" aria-checked={value === mode}
            className={value === mode ? "is-on" : ""} onClick={() => onChange(mode)}>
            {MODE[mode].label}
          </button>
        ))}
      </div>
      <span className="hint">{MODE[value].hint}</span>
    </div>
  );
}
