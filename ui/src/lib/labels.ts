// Hebrew for the service's codes, and the date format. Pure.

/** UTM36N → "UTM 36N", UTM36N_SHORT → "UTM 36N מקוצר", ITM, WGS84; anything else as is. */
export function gridLabel(grid: string): string {
  const utm = /^UTM(\d{1,2})N(_SHORT)?$/.exec(grid);
  if (utm) return `UTM ${utm[1]}N${utm[2] ? " מקוצר" : ""}`;
  return { ITM: "רשת ישראל (ITM)", WGS84: "מעלות (WGS84)" }[grid] ?? grid;
}

export const AREA: Record<string, string> = {
  core: "ישראל, איו״ש ועזה",
  extended: "מדינה שכנה",
};

export const SOURCE: Record<string, { label: string; tone: "good" | "info" | "warn" | "bad" }> = {
  text: { label: "נקרא מהדיווח", tone: "good" },
  text_clock: { label: "שעה מפורשת בטקסט", tone: "info" },
  insert_time: { label: "זמן הקליטה (אין זמן בדיווח)", tone: "warn" },
  none: { label: "אין זמן", tone: "bad" },
};

export const PRECISION: Record<string, string> = {
  minute: "מדויק לדקה",
  hour: "בערך שעה",
  part_of_day: "חלק מהיום",
  day: "רק היום",
  unknown: "דיוק לא ידוע",
};

export const RUNG: Record<string, string> = {
  json_schema: "סכמה מובנית",
  json_object: "מצב JSON",
  plain: "טקסט חופשי",
  merged: "טקסט חופשי, בלי system",
};

export const ORDER: Record<string, string> = {
  as_written: "כפי שנכתב",
  swapped: "הפוך",
};

const WEEKDAYS = ["ראשון", "שני", "שלישי", "רביעי", "חמישי", "שישי", "שבת"];

/** "2025-01-23T20:30" → { date: "יום חמישי, 23.01.2025", time: "20:30" }.
 *  Read as wall-clock text, never through a time zone. */
export function formatLocal(iso: string | null): { date: string; time: string } | null {
  const match = /^(\d{4})-(\d{2})-(\d{2})(?:T(\d{2}):(\d{2}))?/.exec(iso ?? "");
  if (!match) return null;
  const [, y, m, d, hh, mm] = match;
  const weekday = WEEKDAYS[new Date(Number(y), Number(m) - 1, Number(d)).getDay()];
  return { date: `יום ${weekday}, ${d}.${m}.${y}`, time: hh ? `${hh}:${mm}` : "" };
}

/** The current local minute as "YYYY-MM-DDTHH:MM", for a datetime-local field. */
export function nowLocal(): string {
  const now = new Date();
  const pad = (n: number) => String(n).padStart(2, "0");
  return `${now.getFullYear()}-${pad(now.getMonth() + 1)}-${pad(now.getDate())}T${pad(now.getHours())}:${pad(now.getMinutes())}`;
}

/** How a time step reads: an accepted check, a rejection, a conclusion. */
export function stepTone(step: string): "good" | "bad" | "result" | null {
  if (step.startsWith("✓")) return "good";
  if (step.startsWith("✗")) return "bad";
  if (step.startsWith("←")) return "result";
  return null;
}

export const MODE: Record<string, { label: string; hint: string }> = {
  auto: { label: "אוטומטי", hint: "חוקים קודם, מודל רק כשיש ספק" },
  rules: { label: "חוקים בלבד", hint: "בלי מודל בכלל" },
  model: { label: "מודל תמיד", hint: "כל דיווח עובר במודל" },
};

export const REASON: Record<string, string> = {
  relative_time: "ביטוי זמן יחסי",
  several_clocks: "כמה שעות שונות",
  coordinate_hint: "טקסט שנראה כמו נ״צ ולא פוענח",
  ambiguous_coordinate: "נ״צ דו-משמעי",
  forced: "התבקש מודל",
};
