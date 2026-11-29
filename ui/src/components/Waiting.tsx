"use client";

import { useEffect, useState } from "react";

export function Waiting({ started, onCancel }: { started: number; onCancel: () => void }) {
  const [now, setNow] = useState(started);
  useEffect(() => {
    const timer = setInterval(() => setNow(Date.now()), 1000);
    return () => clearInterval(timer);
  }, []);
  const seconds = Math.max(0, Math.round((now - started) / 1000));
  return (
    <div className="card waiting" role="status">
      <div className="shimmer" aria-hidden />
      <p><b>המודל קורא את הדיווח…</b> <span className="muted">{seconds} שנ׳</span></p>
      <p className="muted">במודל מקומי זה יכול לקחת עד דקה.</p>
      <button type="button" className="quiet-button" onClick={onCancel}>ביטול</button>
    </div>
  );
}
