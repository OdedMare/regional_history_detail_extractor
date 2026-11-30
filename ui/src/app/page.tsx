"use client";

import { useRef, useState } from "react";
import { Header } from "@/components/Header";
import { ReportForm } from "@/components/ReportForm";
import { ResultView } from "@/components/ResultView";
import { Waiting } from "@/components/Waiting";
import { EmptyState } from "@/components/EmptyState";
import { api } from "@/services/api";
import type { Extraction, Mode } from "@/types";

type State =
  | { kind: "idle" }
  | { kind: "busy"; started: number }
  | { kind: "done"; result: Extraction }
  | { kind: "error"; message: string };

export default function Page() {
  const [state, setState] = useState<State>({ kind: "idle" });
  const controller = useRef<AbortController | null>(null);

  async function run(content: string, insertTime: string | null, mode: Mode) {
    controller.current?.abort();
    const abort = new AbortController();
    controller.current = abort;
    setState({ kind: "busy", started: Date.now() });
    try {
      const result = await api.extract(content, insertTime, mode, abort.signal);
      setState({ kind: "done", result });
    } catch (reason) {
      if (abort.signal.aborted) return;
      setState({ kind: "error", message: reason instanceof Error ? reason.message : String(reason) });
    }
  }

  function cancel() {
    controller.current?.abort();
    setState({ kind: "idle" });
  }

  return (
    <div className="shell">
      <Header />
      <main className="layout">
        <ReportForm busy={state.kind === "busy"} onSubmit={run} />
        <section className="results" aria-live="polite">
          {state.kind === "idle" && <EmptyState />}
          {state.kind === "busy" && <Waiting started={state.started} onCancel={cancel} />}
          {state.kind === "error" && (
            <div className="card error-card" role="alert">
              <strong>החילוץ נכשל</strong>
              <p>{state.message}</p>
              <p className="muted">בדקו שהשירות והמודל זמינים (הנקודה הירוקה למעלה).</p>
            </div>
          )}
          {state.kind === "done" && <ResultView result={state.result} />}
        </section>
      </main>
    </div>
  );
}
