import { useEffect, useRef, useState } from "react";
import { api } from "./api";
import type { Run } from "./types";

const POLL_MS = 600;

/** Polls a run until it finishes, fetching only new events each time. */
export function useRun(runId: string | null) {
  const [run, setRun] = useState<Run | null>(null);
  const [error, setError] = useState<string | null>(null);
  const runRef = useRef<Run | null>(null);

  useEffect(() => {
    runRef.current = null;
    setRun(null);
    setError(null);
    if (!runId) return;
    let cancelled = false;
    let timer: ReturnType<typeof setTimeout>;

    const tick = async () => {
      try {
        const since = runRef.current?.event_count ?? 0;
        const fresh = await api.getRun(runId, since);
        if (cancelled) return;
        const prevEvents = runRef.current?.events ?? [];
        const merged: Run = { ...fresh, events: [...prevEvents, ...fresh.events] };
        runRef.current = merged;
        setRun(merged);
        if (fresh.status === "queued" || fresh.status === "running") {
          timer = setTimeout(tick, POLL_MS);
        }
      } catch (e) {
        if (!cancelled) setError((e as Error).message);
      }
    };
    tick();
    return () => {
      cancelled = true;
      clearTimeout(timer);
    };
  }, [runId]);

  return { run, error };
}
