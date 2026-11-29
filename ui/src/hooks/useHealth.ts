"use client";

import { useEffect, useState } from "react";
import { api } from "@/services/api";
import type { Health } from "@/types";

/** /health once on load and every 30 s; null while unknown, "down" if unreachable. */
export function useHealth(): Health | "down" | null {
  const [health, setHealth] = useState<Health | "down" | null>(null);
  useEffect(() => {
    let alive = true;
    const check = () => api.health()
      .then((h) => alive && setHealth(h))
      .catch(() => alive && setHealth("down"));
    check();
    const timer = setInterval(check, 30_000);
    return () => { alive = false; clearInterval(timer); };
  }, []);
  return health;
}
