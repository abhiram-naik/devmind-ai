"""Runtime settings, read once from environment variables.

Nothing secret is ever logged or returned by the API. ``ANTHROPIC_API_KEY`` is read by the
Anthropic SDK itself; we only check whether it is present to decide if live mode is available.
"""

from __future__ import annotations

import os
from dataclasses import dataclass, field
from pathlib import Path


def _bool(name: str, default: bool) -> bool:
    raw = os.environ.get(name)
    if raw is None:
        return default
    return raw.strip().lower() in {"1", "true", "yes", "on"}


def _int(name: str, default: int) -> int:
    try:
        return int(os.environ.get(name, default))
    except ValueError:
        return default


@dataclass(frozen=True)
class Settings:
    # LLM
    model: str = field(default_factory=lambda: os.environ.get("DEVMIND_MODEL", "claude-opus-5-5"))
    effort: str = field(default_factory=lambda: os.environ.get("DEVMIND_EFFORT", "high"))
    live_enabled: bool = field(default_factory=lambda: bool(os.environ.get("ANTHROPIC_API_KEY")))
    # Optional shared secret so a public deployment does not spend your API credits for strangers.
    live_access_code: str = field(default_factory=lambda: os.environ.get("LIVE_ACCESS_CODE", ""))

    # Agent limits
    max_steps: int = field(default_factory=lambda: _int("DEVMIND_MAX_STEPS", 25))
    max_concurrent_runs: int = field(default_factory=lambda: _int("DEVMIND_MAX_CONCURRENT_RUNS", 3))
    demo_step_delay: float = field(default_factory=lambda: float(os.environ.get("DEVMIND_DEMO_DELAY", "0.35")))

    # Sandbox limits
    test_timeout_s: int = field(default_factory=lambda: _int("DEVMIND_TEST_TIMEOUT", 20))
    test_memory_mb: int = field(default_factory=lambda: _int("DEVMIND_TEST_MEMORY_MB", 512))

    # Uploads (off by default: uploaded code is untrusted and gets executed by run_tests)
    allow_uploads: bool = field(default_factory=lambda: _bool("ALLOW_UPLOADS", False))
    max_upload_bytes: int = 2 * 1024 * 1024
    max_upload_files: int = 200

    # Where the built React app lives (served at "/")
    static_dir: Path = field(
        default_factory=lambda: Path(
            os.environ.get("STATIC_DIR", str(Path(__file__).resolve().parent.parent / "frontend" / "dist"))
        )
    )


def get_settings() -> Settings:
    return Settings()
