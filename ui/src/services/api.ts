import type { Extraction, Health, Mode } from "@/types";

/** Every call goes to /api/*, which next.config.ts proxies to the service. */
async function request<T>(path: string, options?: RequestInit): Promise<T> {
  let response: Response;
  try {
    response = await fetch(`/api${path}`, {
      ...options,
      cache: "no-store",
      headers: { "Content-Type": "application/json", ...options?.headers },
    });
  } catch (reason) {
    if (options?.signal?.aborted) throw reason;
    throw new Error("לא ניתן להתחבר לשרת החילוץ");
  }
  const data = await response.json().catch(() => ({}));
  if (!response.ok) throw new Error(errorMessage(response.status, data));
  return data as T;
}

/** The service answers `{detail: "<Hebrew>"}`; a validation error's detail is a list. */
export function errorMessage(status: number, data: unknown): string {
  const detail = (data as { detail?: unknown })?.detail;
  if (typeof detail === "string" && detail) return detail;
  if (Array.isArray(detail)) return "הבקשה לא תקינה: " + detail.map((d) => d?.msg ?? "").join("; ");
  if (status === 502) return "המודל לא ענה";
  if (status >= 500) return `שגיאת שרת (${status})`;
  return `הבקשה נכשלה (${status})`;
}

export const api = {
  health: () => request<Health>("/health"),
  extract: (content: string, insertTime: string | null, mode: Mode, signal?: AbortSignal) =>
    request<Extraction>("/extract", {
      method: "POST",
      body: JSON.stringify({ content, insert_time: insertTime || null, trace: true, mode }),
      signal,
    }),
};
