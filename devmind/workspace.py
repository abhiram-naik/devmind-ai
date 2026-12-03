"""An isolated, throw-away copy of a repository that the agent is allowed to touch.

Every path the agent gives us goes through :meth:`Workspace.resolve`, which rejects absolute
paths, ``..`` escapes and symlinks, so a tool call can never read or write outside the copy.
"""

from __future__ import annotations

import difflib
import io
import re
import shutil
import tempfile
import zipfile
from pathlib import Path, PurePosixPath

IGNORED_DIRS = {".git", "__pycache__", ".pytest_cache", "node_modules", ".venv", "venv"}
MAX_READ_BYTES = 100_000
MAX_WRITE_BYTES = 200_000
MAX_SEARCH_HITS = 50


class WorkspaceError(Exception):
    """Raised for anything the agent asked for that is not allowed or does not exist."""


class Workspace:
    def __init__(self, root: Path):
        self.root = root.resolve()
        self._original: dict[str, str] = self._snapshot()

    # ---------- construction ----------

    @classmethod
    def from_directory(cls, source: Path) -> Workspace:
        tmp = Path(tempfile.mkdtemp(prefix="devmind-"))
        dest = tmp / "repo"
        shutil.copytree(source, dest, ignore=shutil.ignore_patterns(*IGNORED_DIRS), symlinks=False)
        return cls(dest)

    @classmethod
    def from_zip(cls, data: bytes, max_bytes: int, max_files: int) -> Workspace:
        if len(data) > max_bytes:
            raise WorkspaceError(f"zip is larger than {max_bytes // 1024} KB")
        try:
            zf = zipfile.ZipFile(io.BytesIO(data))
        except zipfile.BadZipFile as exc:
            raise WorkspaceError("not a valid zip file") from exc

        members = [m for m in zf.infolist() if not m.is_dir()]
        if len(members) > max_files:
            raise WorkspaceError(f"zip has more than {max_files} files")
        if sum(m.file_size for m in members) > max_bytes * 5:
            raise WorkspaceError("zip expands to too much data")

        # If everything sits under one top-level folder (GitHub "Download ZIP"), strip it.
        parts = [PurePosixPath(m.filename).parts for m in members]
        prefix = parts[0][0] if parts and all(len(p) > 1 and p[0] == parts[0][0] for p in parts) else None

        tmp = Path(tempfile.mkdtemp(prefix="devmind-"))
        dest = (tmp / "repo").resolve()
        dest.mkdir()
        for m, p in zip(members, parts, strict=True):
            rel = p[1:] if prefix else p
            if not rel or any(part in ("..", "") for part in rel) or PurePosixPath(m.filename).is_absolute():
                raise WorkspaceError(f"unsafe path in zip: {m.filename}")
            if any(part in IGNORED_DIRS for part in rel):
                continue
            # Zip entries with the symlink bit set are skipped, never followed.
            if (m.external_attr >> 16) & 0o170000 == 0o120000:
                continue
            target = dest.joinpath(*rel).resolve()
            if not target.is_relative_to(dest):
                raise WorkspaceError(f"unsafe path in zip: {m.filename}")
            target.parent.mkdir(parents=True, exist_ok=True)
            target.write_bytes(zf.read(m))
        return cls(dest)

    def cleanup(self) -> None:
        shutil.rmtree(self.root.parent, ignore_errors=True)

    # ---------- path safety ----------

    def resolve(self, rel_path: str) -> Path:
        rel_path = (rel_path or "").strip().replace("\\", "/")
        if rel_path in ("", "."):
            return self.root
        if rel_path.startswith("/") or re.match(r"^[A-Za-z]:", rel_path):
            raise WorkspaceError("absolute paths are not allowed; use a path relative to the repo root")
        if ".." in PurePosixPath(rel_path).parts:
            raise WorkspaceError("'..' is not allowed in paths")
        candidate = self.root / rel_path
        # Reject symlinks anywhere along the path, then double check the resolved location.
        cur = self.root
        for part in PurePosixPath(rel_path).parts:
            cur = cur / part
            if cur.is_symlink():
                raise WorkspaceError("symlinks are not allowed")
        resolved = candidate.resolve()
        if not resolved.is_relative_to(self.root):
            raise WorkspaceError("path escapes the workspace")
        return resolved

    def _rel(self, p: Path) -> str:
        return p.relative_to(self.root).as_posix()

    # ---------- file operations (each one backs an agent tool) ----------

    def iter_files(self) -> list[str]:
        out = []
        for p in sorted(self.root.rglob("*")):
            if any(part in IGNORED_DIRS for part in p.relative_to(self.root).parts):
                continue
            if p.is_file() and not p.is_symlink():
                out.append(self._rel(p))
        return out

    def list_files(self) -> str:
        files = self.iter_files()
        return "\n".join(files) if files else "(empty repository)"

    def read_file(self, path: str) -> str:
        p = self.resolve(path)
        if not p.is_file():
            raise WorkspaceError(f"file not found: {path}")
        data = p.read_bytes()[:MAX_READ_BYTES]
        text = data.decode("utf-8", errors="replace")
        numbered = "\n".join(f"{i:4d} | {line}" for i, line in enumerate(text.splitlines(), 1))
        return numbered or "(empty file)"

    def search(self, pattern: str) -> str:
        try:
            rx = re.compile(pattern)
        except re.error:
            rx = re.compile(re.escape(pattern))
        hits: list[str] = []
        for rel in self.iter_files():
            try:
                lines = (self.root / rel).read_text(encoding="utf-8").splitlines()
            except (UnicodeDecodeError, OSError):
                continue
            for i, line in enumerate(lines, 1):
                if rx.search(line):
                    hits.append(f"{rel}:{i}: {line.strip()}")
                    if len(hits) >= MAX_SEARCH_HITS:
                        return "\n".join(hits) + "\n(more matches truncated)"
        return "\n".join(hits) if hits else "no matches"

    def write_file(self, path: str, content: str) -> str:
        if len(content.encode()) > MAX_WRITE_BYTES:
            raise WorkspaceError("file content is too large")
        p = self.resolve(path)
        if p == self.root:
            raise WorkspaceError("a file path is required")
        p.parent.mkdir(parents=True, exist_ok=True)
        p.write_text(content, encoding="utf-8")
        return f"wrote {len(content.splitlines())} lines to {path}"

    def edit_file(self, path: str, old_str: str, new_str: str) -> str:
        p = self.resolve(path)
        if not p.is_file():
            raise WorkspaceError(f"file not found: {path}")
        text = p.read_text(encoding="utf-8")
        count = text.count(old_str) if old_str else 0
        if count == 0:
            raise WorkspaceError("old_str was not found in the file; read the file again and copy it exactly")
        if count > 1:
            raise WorkspaceError(f"old_str appears {count} times; include more surrounding lines so it is unique")
        p.write_text(text.replace(old_str, new_str, 1), encoding="utf-8")
        return f"edited {path}"

    # ---------- diff ----------

    def _snapshot(self) -> dict[str, str]:
        snap = {}
        for rel in self.iter_files():
            try:
                snap[rel] = (self.root / rel).read_text(encoding="utf-8")
            except (UnicodeDecodeError, OSError):
                continue
        return snap

    def diff(self) -> str:
        current = self._snapshot()
        chunks: list[str] = []
        for rel in sorted(set(self._original) | set(current)):
            before = self._original.get(rel)
            after = current.get(rel)
            if before == after:
                continue
            chunks.extend(
                difflib.unified_diff(
                    (before or "").splitlines(keepends=True),
                    (after or "").splitlines(keepends=True),
                    fromfile=f"a/{rel}" if before is not None else "/dev/null",
                    tofile=f"b/{rel}" if after is not None else "/dev/null",
                )
            )
            if chunks and not chunks[-1].endswith("\n"):
                chunks[-1] += "\n"
        return "".join(chunks)

    def changed_files(self) -> list[str]:
        current = self._snapshot()
        return sorted(r for r in set(self._original) | set(current) if self._original.get(r) != current.get(r))
