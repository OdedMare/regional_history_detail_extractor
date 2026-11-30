"use client";

import { Clock3, Sparkles, Wand2, X } from "lucide-react";
import { useState } from "react";
import { ModePicker } from "@/components/ModePicker";
import { nowLocal } from "@/lib/labels";
import { SAMPLES } from "@/lib/samples";
import { parsePasted } from "@/lib/whatsapp";
import type { Mode } from "@/types";

interface Props {
  busy: boolean;
  onSubmit: (content: string, insertTime: string | null, mode: Mode) => void;
}

export function ReportForm({ busy, onSubmit }: Props) {
  const [text, setText] = useState("");
  const [insertTime, setInsertTime] = useState("");
  const [timeTouched, setTimeTouched] = useState(false);
  const [sample, setSample] = useState(0);
  const [mode, setMode] = useState<Mode>("auto");
  const pasted = parsePasted(text);

  function change(value: string) {
    setText(value);
    const parsed = parsePasted(value);
    // A time read from the pasted line wins until the user sets one themselves.
    if (parsed.insertTime && !timeTouched) setInsertTime(parsed.insertTime);
  }

  function submit() {
    if (!pasted.content.trim() || busy) return;
    onSubmit(pasted.content, insertTime || null, mode);
  }

  function loadSample() {
    setTimeTouched(false);
    const value = SAMPLES[sample % SAMPLES.length];
    setSample(sample + 1);
    setText(value);
    setInsertTime(parsePasted(value).insertTime ?? "");
  }

  function clear() {
    setText("");
    setInsertTime("");
    setTimeTouched(false);
  }

  return (
    <form className="card form" onSubmit={(e) => { e.preventDefault(); submit(); }}>
      <label className="field">
        <span className="field-label">הדיווח</span>
        <textarea
          value={text}
          rows={10}
          dir="rtl"
          placeholder={"הדביקו כאן דיווח, למשל:\n*שומרון-* ז.א בשעה 20:30 סמוך ליצהר, נ.צ 714103/594828"}
          onChange={(e) => change(e.target.value)}
          onKeyDown={(e) => { if (e.key === "Enter" && (e.metaKey || e.ctrlKey)) submit(); }}
        />
      </label>

      {pasted.insertTime && (
        <p className="pasted-note">
          <Sparkles size={14} /> זוהתה שורת וואטסאפ: זמן הקליטה נלקח ממנה
          {pasted.sender ? <> · שולח: <bdi>{pasted.sender}</bdi></> : null}
        </p>
      )}
      {pasted.messages > 1 && (
        <p className="pasted-note is-warn">
          הודבקו {pasted.messages} הודעות. כולן ייקראו כדיווח אחד, עם הזמן של הראשונה.
        </p>
      )}

      <div className="field">
        <span className="field-label">זמן קליטת הדיווח (העוגן לזמנים יחסיים)</span>
        <div className="row">
          <input
            type="datetime-local"
            value={insertTime}
            onChange={(e) => { setInsertTime(e.target.value); setTimeTouched(true); }}
          />
          <button type="button" className="quiet-button" onClick={() => { setInsertTime(nowLocal()); setTimeTouched(true); }}>
            <Clock3 size={16} /> עכשיו
          </button>
        </div>
        <span className="hint">ריק = עכשיו. &quot;אמש&quot; ו&quot;לפני כשעה&quot; נמדדים מהזמן הזה.</span>
      </div>

      <ModePicker value={mode} onChange={setMode} />

      <div className="actions">
        <button type="submit" className="primary-button" disabled={busy || !pasted.content.trim()}>
          <Wand2 size={18} /> {busy ? "מחלץ…" : "חלץ"}
        </button>
        <button type="button" className="quiet-button" onClick={loadSample}>דוגמה</button>
        {text && (
          <button type="button" className="quiet-button" onClick={clear}><X size={16} /> נקה</button>
        )}
        <span className="hint kbd-hint">Ctrl + Enter</span>
      </div>
    </form>
  );
}
