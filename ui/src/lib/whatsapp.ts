// A line pasted from a WhatsApp export carries the report's insert time and
// sender before the text:
//   Android: "23.1.2025, 15:03 - ‏‪+972 52-924-1827‬‏: *שומרון-* ז.א …"
//   iOS:     "[23/01/2025, 15:03:12] חמ"ל: *שומרון-* ז.א …"
// Reading it here saves typing the time by hand. Pure: tested in tests/.

export interface PastedReport {
  content: string;
  insertTime: string | null; // "YYYY-MM-DDTHH:MM", local
  sender: string | null;
  messages: number; // how many WhatsApp messages were pasted
}

const ANDROID = /^\s*(\d{1,2})[./](\d{1,2})[./](\d{2,4}),?\s+(\d{1,2}):(\d{2})\s+-\s+([^:\n]{1,80}?):\s*/u;
const IOS = /^\s*\[(\d{1,2})[./](\d{1,2})[./](\d{2,4}),?\s+(\d{1,2}):(\d{2})(?::\d{2})?\]\s*([^:\n]{1,80}?):\s*/u;
const LINE_START = /^\s*\[?\d{1,2}[./]\d{1,2}[./]\d{2,4},?\s+\d{1,2}:\d{2}/gmu;
// Bidi marks and isolates WhatsApp wraps phone numbers in.
const INVISIBLE = /[‎‏‪-‮⁦-⁩]/gu;
const EDITED = /[\s\u200e\u200f]*<(?:ההודעה נערכה|This message was edited)>\s*$/u;

export function parsePasted(pasted: string): PastedReport {
  // An iOS line can start with a direction mark before "[".
  const text = pasted.replace(/^[\s‎‏]+/u, "");
  const messages = (text.match(LINE_START) ?? []).length;
  const match = ANDROID.exec(text) ?? IOS.exec(text);
  if (!match) return { content: pasted, insertTime: null, sender: null, messages };
  const [whole, day, month, rawYear, hour, minute, sender] = match;
  const year = rawYear.length === 2 ? `20${rawYear}` : rawYear;
  const insertTime = `${year}-${pad(month)}-${pad(day)}T${pad(hour)}:${minute}`;
  const content = text.slice(whole.length).replace(EDITED, "").trim();
  return { content, insertTime, sender: sender.replace(INVISIBLE, "").trim() || null, messages };
}

function pad(value: string): string {
  return value.padStart(2, "0");
}
