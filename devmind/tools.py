"""The tools the agent can call, as Claude tool definitions plus a dispatcher.

The same dispatcher is used in live (Claude) mode and demo mode, so the file reads, edits and
test runs you see in the UI are always real, whichever "brain" chose them.
"""

from __future__ import annotations

from dataclasses import dataclass, field
from typing import Any

from .sandbox import TestResult, run_tests
from .workspace import Workspace, WorkspaceError


def _schema(props: dict[str, Any]) -> dict[str, Any]:
    return {
        "type": "object",
        "properties": props,
        "required": list(props),
        "additionalProperties": False,
    }


_S = {"type": "string"}

TOOL_DEFINITIONS: list[dict[str, Any]] = [
    {
        "name": "update_plan",
        "description": "Record or revise your step-by-step plan. Call this first, before any other tool, "
        "and again whenever the plan changes. Each step is one short sentence.",
        "input_schema": _schema({"steps": {"type": "array", "items": _S}}),
    },
    {
        "name": "list_files",
        "description": "List every file in the repository (paths relative to the repo root).",
        "input_schema": _schema({}),
    },
    {
        "name": "read_file",
        "description": "Read a UTF-8 text file. Lines are returned with line numbers ('  12 | code'); "
        "the numbers and ' | ' are not part of the file.",
        "input_schema": _schema({"path": _S}),
    },
    {
        "name": "search_code",
        "description": "Search all files with a Python regular expression. Returns 'path:line: text' matches.",
        "input_schema": _schema({"pattern": _S}),
    },
    {
        "name": "edit_file",
        "description": "Replace exactly one occurrence of old_str with new_str in a file. old_str must match the "
        "file byte for byte (without line numbers) and be unique; include surrounding lines if needed.",
        "input_schema": _schema({"path": _S, "old_str": _S, "new_str": _S}),
    },
    {
        "name": "write_file",
        "description": "Create a new file or overwrite an existing one with the full content given.",
        "input_schema": _schema({"path": _S, "content": _S}),
    },
    {
        "name": "run_tests",
        "description": "Run the repository's test suite with pytest in a sandbox and return the result summary "
        "and output. Use it to reproduce the problem first and to verify your change at the end.",
        "input_schema": _schema({}),
    },
    {
        "name": "finish",
        "description": "Call exactly once when you are done. Give a short summary of the root cause, what you "
        "changed and the final test result.",
        "input_schema": _schema({"summary": _S}),
    },
]

for _t in TOOL_DEFINITIONS:
    _t["strict"] = True

TOOL_NAMES = {t["name"] for t in TOOL_DEFINITIONS}


@dataclass
class ToolOutcome:
    output: str
    is_error: bool = False
    test_result: TestResult | None = None
    plan: list[str] | None = None
    finished_summary: str | None = None
    extra: dict[str, Any] = field(default_factory=dict)


def execute_tool(
    ws: Workspace, name: str, args: dict[str, Any], *, test_timeout_s: int = 20, test_memory_mb: int = 512
) -> ToolOutcome:
    """Run one tool call. Never raises for bad input: errors come back as is_error results so the
    model can read them and correct itself."""
    if not isinstance(args, dict):
        return ToolOutcome("tool input must be a JSON object", is_error=True)
    try:
        if name == "update_plan":
            steps = [str(s).strip() for s in args.get("steps", []) if str(s).strip()]
            if not steps:
                return ToolOutcome("plan must have at least one step", is_error=True)
            return ToolOutcome(f"plan recorded ({len(steps)} steps)", plan=steps[:12])
        if name == "list_files":
            return ToolOutcome(ws.list_files())
        if name == "read_file":
            return ToolOutcome(ws.read_file(_req(args, "path")))
        if name == "search_code":
            return ToolOutcome(ws.search(_req(args, "pattern")))
        if name == "edit_file":
            return ToolOutcome(ws.edit_file(_req(args, "path"), _req(args, "old_str"), str(args.get("new_str", ""))))
        if name == "write_file":
            return ToolOutcome(ws.write_file(_req(args, "path"), str(args.get("content", ""))))
        if name == "run_tests":
            res = run_tests(ws.root, timeout_s=test_timeout_s, memory_mb=test_memory_mb)
            return ToolOutcome(f"{res.summary()}\n\n{res.output}", test_result=res)
        if name == "finish":
            summary = str(args.get("summary", "")).strip() or "(no summary)"
            return ToolOutcome("done", finished_summary=summary)
        return ToolOutcome(f"unknown tool: {name}", is_error=True)
    except WorkspaceError as exc:
        return ToolOutcome(f"error: {exc}", is_error=True)


def _req(args: dict[str, Any], key: str) -> str:
    val = args.get(key)
    if not isinstance(val, str) or not val:
        raise WorkspaceError(f"'{key}' is required and must be a non-empty string")
    return val
