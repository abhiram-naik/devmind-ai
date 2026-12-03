"""Runs a repository's tests in a separate, resource-limited process.

This is defence in depth for a demo, not a hard security boundary:

* only one fixed command can run (``python -m pytest``); the agent cannot choose a command
* the child gets a scrubbed environment (no API keys, no proxy settings) and a fake HOME
* CPU time, memory, file size and process count are capped with ``setrlimit`` (Linux/macOS)
* the whole process group is killed on timeout, and output is truncated

For a public multi-tenant service you would add a container or gVisor/Firecracker sandbox per
run with no network; see INTERVIEW_NOTES.md.
"""

from __future__ import annotations

import os
import re
import signal
import subprocess
import sys
import time
from dataclasses import asdict, dataclass
from pathlib import Path

MAX_OUTPUT_CHARS = 12_000


@dataclass
class TestResult:
    passed: int
    failed: int
    errors: int
    exit_code: int
    timed_out: bool
    duration_s: float
    output: str

    @property
    def ok(self) -> bool:
        return self.exit_code == 0 and not self.timed_out

    def to_dict(self) -> dict:
        d = asdict(self)
        d["ok"] = self.ok
        return d

    def summary(self) -> str:
        if self.timed_out:
            return "tests TIMED OUT"
        return f"{self.passed} passed, {self.failed} failed, {self.errors} errors (exit code {self.exit_code})"


def _limits(cpu_s: int, mem_mb: int):  # pragma: no cover - runs in the child process
    def apply() -> None:
        import resource

        os.setsid()
        # A little above the wall-clock timeout, so the timeout normally fires first.
        resource.setrlimit(resource.RLIMIT_CPU, (cpu_s + 1, cpu_s + 2))
        mem = mem_mb * 1024 * 1024
        try:
            resource.setrlimit(resource.RLIMIT_AS, (mem, mem))
        except (ValueError, OSError):
            pass
        resource.setrlimit(resource.RLIMIT_FSIZE, (10 * 1024 * 1024, 10 * 1024 * 1024))
        try:
            resource.setrlimit(resource.RLIMIT_NPROC, (64, 64))
        except (ValueError, OSError):
            pass

    return apply


def _count(pattern: str, text: str) -> int:
    m = re.search(rf"(\d+) {pattern}", text)
    return int(m.group(1)) if m else 0


def run_tests(repo: Path, timeout_s: int = 20, memory_mb: int = 512) -> TestResult:
    home = repo.parent / "home"
    home.mkdir(exist_ok=True)
    env = {
        "PATH": os.environ.get("PATH", "/usr/bin:/bin"),
        "HOME": str(home),
        "PYTHONDONTWRITEBYTECODE": "1",
        "PYTHONHASHSEED": "0",
        "LANG": "C.UTF-8",
        # Point HTTP clients at a dead proxy so stray network calls fail fast.
        "http_proxy": "http://127.0.0.1:9",
        "https_proxy": "http://127.0.0.1:9",
    }
    cmd = [sys.executable, "-m", "pytest", "-q", "-p", "no:cacheprovider", "--color=no"]
    use_limits = sys.platform != "win32"
    start = time.monotonic()
    proc = subprocess.Popen(
        cmd,
        cwd=repo,
        env=env,
        stdout=subprocess.PIPE,
        stderr=subprocess.STDOUT,
        stdin=subprocess.DEVNULL,
        text=True,
        preexec_fn=_limits(timeout_s, memory_mb) if use_limits else None,
    )
    timed_out = False
    try:
        out, _ = proc.communicate(timeout=timeout_s)
    except subprocess.TimeoutExpired:
        timed_out = True
        try:
            os.killpg(proc.pid, signal.SIGKILL)
        except (ProcessLookupError, PermissionError, AttributeError):
            proc.kill()
        out, _ = proc.communicate()
    # The kernel's CPU limit (SIGXCPU/SIGKILL) can beat the wall-clock timeout on a busy machine;
    # either way the tests ran too long.
    if proc.returncode in (-signal.SIGKILL, -getattr(signal, "SIGXCPU", 24)):
        timed_out = True
    duration = time.monotonic() - start

    out = out or ""
    if len(out) > MAX_OUTPUT_CHARS:
        out = out[:2000] + "\n...(output truncated)...\n" + out[-(MAX_OUTPUT_CHARS - 2000) :]

    tail = out[-2000:]
    return TestResult(
        passed=_count("passed", tail),
        failed=_count("failed", tail),
        errors=_count(r"errors?", tail),
        exit_code=-9 if timed_out else proc.returncode,
        timed_out=timed_out,
        duration_s=round(duration, 2),
        output=out,
    )
