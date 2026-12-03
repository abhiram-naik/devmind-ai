"""Built-in sample repositories (each with a task and a demo-mode script)."""

from __future__ import annotations

import json
from dataclasses import dataclass
from functools import lru_cache
from pathlib import Path
from typing import Any

SAMPLES_DIR = Path(__file__).resolve().parent / "samples"


@dataclass(frozen=True)
class Sample:
    id: str
    title: str
    description: str
    task: str
    demo: dict[str, Any]
    repo_dir: Path

    def public(self) -> dict[str, Any]:
        files = sorted(
            p.relative_to(self.repo_dir).as_posix()
            for p in self.repo_dir.rglob("*")
            if p.is_file() and "__pycache__" not in p.parts
        )
        return {"id": self.id, "title": self.title, "description": self.description, "task": self.task, "files": files}


@lru_cache
def load_samples() -> dict[str, Sample]:
    out: dict[str, Sample] = {}
    for meta in sorted(SAMPLES_DIR.glob("*/sample.json")):
        data = json.loads(meta.read_text(encoding="utf-8"))
        sid = meta.parent.name
        out[sid] = Sample(
            id=sid,
            title=data["title"],
            description=data["description"],
            task=data["task"],
            demo=data["demo"],
            repo_dir=meta.parent / "repo",
        )
    return out
