"""Demo mode: a scripted "brain" so the live site works without an API key.

The *decisions* come from a pre-written script per sample repo, but every tool call still runs
for real: files are really read and edited and pytest really runs in the sandbox. The script also
reacts to real results (it quotes the actual failing tests and reports the actual final count),
and if an edit fails it says so instead of pretending.
"""

from __future__ import annotations

import re
import time
from typing import Any

from .base import ToolCall, Turn


def _last_tool_results(messages: list[dict[str, Any]]) -> list[str]:
    if not messages or messages[-1]["role"] != "user" or isinstance(messages[-1]["content"], str):
        return []
    return [str(b.get("content", "")) for b in messages[-1]["content"] if b.get("type") == "tool_result"]


def _failed_tests(output: str) -> list[str]:
    names = re.findall(r"^FAILED (\S+)", output, flags=re.M)
    return [n.split(" ")[0] for n in names]


class DemoBrain:
    name = "demo"

    def __init__(self, script: dict[str, Any], delay_s: float = 0.0):
        self.delay_s = delay_s
        self._i = 0
        self._steps: list[tuple[str, str, dict[str, Any]]] = [
            (
                "I'll start with a plan, then reproduce the problem before changing anything.",
                "update_plan",
                {"steps": script["plan"]},
            ),
            ("First, a quick look at the repository layout.", "list_files", {}),
            ("Now I'll run the test suite to see the current state.", "run_tests", {}),
        ]
        for item in script.get("investigate", []):
            self._steps.append((item["say"], item["tool"], item["input"]))
        for edit in script.get("edits", []):
            self._steps.append(
                (
                    edit["say"],
                    "edit_file",
                    {"path": edit["path"], "old_str": edit["old_str"], "new_str": edit["new_str"]},
                )
            )
        self._steps.append(("Changes are in. Re-running the full test suite to verify.", "run_tests", {}))
        self._summary = script["summary"]
        self._edit_failed = False

    def next_turn(self, system: str, messages: list[dict[str, Any]]) -> Turn:
        if self.delay_s:
            time.sleep(self.delay_s)
        results = _last_tool_results(messages)
        last = results[-1] if results else ""
        if last.startswith("error:"):
            self._edit_failed = True

        if self._i >= len(self._steps):
            status = last.splitlines()[0] if last else "unknown"
            if self._edit_failed:
                summary = (
                    "One of the scripted edits did not apply, so this demo run is incomplete. "
                    f"Final test run: {status}."
                )
            else:
                summary = f"{self._summary}\n\nFinal test run: {status}."
            return self._turn("All done.", "finish", {"summary": summary})

        say, tool, args = self._steps[self._i]
        # React to the first real test run by naming the failures it actually reported.
        if self._i == 3 and last:
            failed = _failed_tests(last)
            if failed:
                say = (
                    f"The run shows {len(failed)} failing test(s): "
                    + ", ".join(f"`{f}`" for f in failed[:5])
                    + ". "
                    + say
                )
            else:
                say = "Interesting: nothing is failing yet. " + say
        self._i += 1
        return self._turn(say, tool, args)

    def _turn(self, text: str, tool: str, args: dict[str, Any]) -> Turn:
        call_id = f"demo_{self._i}_{tool}"
        raw = [
            {"type": "text", "text": text},
            {"type": "tool_use", "id": call_id, "name": tool, "input": args},
        ]
        return Turn(raw_content=raw, text=text, tool_calls=[ToolCall(call_id, tool, args)], stop_reason="tool_use")
