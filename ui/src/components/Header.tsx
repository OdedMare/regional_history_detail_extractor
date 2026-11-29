"use client";

import { Moon, Sun } from "lucide-react";
import { useHealth } from "@/hooks/useHealth";
import { useTheme } from "@/hooks/useTheme";

export function Header() {
  const health = useHealth();
  const { theme, toggle } = useTheme();
  const up = health !== null && health !== "down";
  const status = health === null ? "בודק…"
    : health === "down" ? "השירות לא זמין"
    : `${health.model}${health.database ? "" : " · אין חיבור לבסיס"}`;
  return (
    <header className="topbar">
      <div className="brand">
        <span className="brand-mark" aria-hidden>נ״צ</span>
        <div>
          <h1>חילוץ פרטי דיווח</h1>
          <p className="muted">מתי ואיפה, ואיך זה הוחלט</p>
        </div>
      </div>
      <div className="topbar-side">
        <span className={`status ${up ? (health.database ? "is-up" : "is-partial") : health === null ? "" : "is-down"}`}
          title={up ? health.model_url : undefined}>
          <span className="dot" aria-hidden /> {status}
        </span>
        <button className="icon-button" type="button" onClick={toggle}
          aria-label={theme === "dark" ? "מצב בהיר" : "מצב כהה"}>
          {theme === "dark" ? <Sun size={18} /> : <Moon size={18} />}
        </button>
      </div>
    </header>
  );
}
