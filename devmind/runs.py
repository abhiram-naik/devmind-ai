"""In-memory run state shared between the agent thread and the HTTP API."""

from __future__ import annotations

import threading
import time
import uuid
from collections import OrderedDict
from dataclasses import dataclass, field
from typing import Any

MAX_KEPT_RUNS = 100


@dataclass
class Run:
    task: str
    mode: str  # "demo" | "claude"
    source: str  # sample id or "upload"
    id: str = field(default_factory=lambda: uuid.uuid4().hex[:12])
    status: str = "queued"  # queued | running | succeeded | failed | error
    created_at: float = field(default_factory=time.time)
    finished_at: float | None = None
    plan: list[str] = field(default_factory=list)
    events: list[dict[str, Any]] = field(default_factory=list)
    diff: str = ""
    changed_files: list[str] = field(default_factory=list)
    tests_before: dict[str, Any] | None = None
    tests_after: dict[str, Any] | None = None
    summary: str = ""
    error: str = ""
    steps: int = 0
    input_tokens: int = 0
    output_tokens: int = 0
    _lock: threading.Lock = field(default_factory=threading.Lock, repr=False)

    def emit(self, kind: str, **data: Any) -> None:
        with self._lock:
            self.events.append({"seq": len(self.events), "type": kind, "ts": round(time.time(), 3), **data})

    def update(self, **fields: Any) -> None:
        with self._lock:
            for k, v in fields.items():
                setattr(self, k, v)

    def to_dict(self, since: int = 0) -> dict[str, Any]:
        with self._lock:
            return {
                "id": self.id,
                "task": self.task,
                "mode": self.mode,
                "source": self.source,
                "status": self.status,
                "created_at": self.created_at,
                "finished_at": self.finished_at,
                "plan": list(self.plan),
                "events": self.events[since:],
                "event_count": len(self.events),
                "diff": self.diff,
                "changed_files": list(self.changed_files),
                "tests_before": self.tests_before,
                "tests_after": self.tests_after,
                "summary": self.summary,
                "error": self.error,
                "steps": self.steps,
                "usage": {"input_tokens": self.input_tokens, "output_tokens": self.output_tokens},
            }


class RunStore:
    def __init__(self) -> None:
        self._runs: OrderedDict[str, Run] = OrderedDict()
        self._lock = threading.Lock()

    def add(self, run: Run) -> Run:
        with self._lock:
            self._runs[run.id] = run
            while len(self._runs) > MAX_KEPT_RUNS:
                self._runs.popitem(last=False)
        return run

    def get(self, run_id: str) -> Run | None:
        with self._lock:
            return self._runs.get(run_id)

    def active_count(self) -> int:
        with self._lock:
            return sum(1 for r in self._runs.values() if r.status in ("queued", "running"))
