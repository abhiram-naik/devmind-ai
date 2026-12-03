"""Live mode without network: a fake Anthropic client replays a realistic tool-use conversation."""

from types import SimpleNamespace as NS

import pytest

from devmind.agent import run_agent
from devmind.llm.anthropic_brain import AnthropicBrain
from devmind.runs import Run
from devmind.samples import load_samples
from devmind.workspace import Workspace


def _tool(i, name, **inp):
    return NS(type="tool_use", id=f"toolu_{i}", name=name, input=inp)


def _resp(*blocks, stop="tool_use"):
    return NS(content=list(blocks), stop_reason=stop, usage=NS(input_tokens=100, output_tokens=20))


class FakeMessages:
    def __init__(self, responses):
        self.responses = list(responses)
        self.calls = []

    def create(self, **kwargs):
        self.calls.append({**kwargs, "messages": list(kwargs["messages"])})  # snapshot: the loop mutates it
        return self.responses.pop(0)


class FakeClient:
    def __init__(self, responses):
        self.beta = NS(messages=FakeMessages(responses))


GUARD = "    if not values:\n        raise ValueError('empty list')\n    return sum(values) / len(values)"

SCRIPT = [
    _resp(
        NS(type="thinking", thinking="Reproduce first."),
        NS(type="text", text="Planning."),
        _tool(1, "update_plan", steps=["run tests", "fix", "verify"]),
    ),
    _resp(_tool(2, "run_tests")),
    _resp(_tool(3, "read_file", path="calc.py")),
    # Two parallel tool calls in one turn; results must go back in a single user message.
    _resp(
        _tool(4, "edit_file", path="calc.py", old_str="    return sum(values) / len(values)", new_str=GUARD),
        _tool(5, "edit_file", path="calc.py", old_str="(new - old) / new", new_str="(new - old) / old"),
    ),
    _resp(_tool(6, "run_tests")),
    _resp(_tool(7, "finish", summary="Fixed two bugs.")),
]


def _run(responses):
    sample = load_samples()["calculator"]
    client = FakeClient(responses)
    brain = AnthropicBrain("claude-opus-5-5", "high", client=client)
    ws = Workspace.from_directory(sample.repo_dir)
    run = Run(task=sample.task, mode="claude", source="calculator")
    try:
        run_agent(run, ws, brain)
    finally:
        ws.cleanup()
    return run, client.beta.messages


def test_live_loop_with_fake_client():
    run, messages = _run(SCRIPT)
    assert run.status == "succeeded"
    assert run.summary == "Fixed two bugs."
    assert run.tests_before["failed"] == 3 and run.tests_after["ok"]
    assert run.input_tokens == 600 and run.steps == 6
    assert any(e["type"] == "thinking" for e in run.events)

    first = messages.calls[0]
    assert first["model"] == "claude-opus-5-5"
    assert first["thinking"]["type"] == "adaptive"
    assert first["output_config"] == {"effort": "high"}
    assert first["fallbacks"] == "default"
    assert all(t["strict"] and t["input_schema"]["additionalProperties"] is False for t in first["tools"])

    # The 5th request carries both tool results from the parallel turn in ONE user message.
    convo = messages.calls[4]["messages"]
    last_user = convo[-1]
    assert last_user["role"] == "user" and len(last_user["content"]) == 2
    assert {b["tool_use_id"] for b in last_user["content"]} == {"toolu_4", "toolu_5"}


def test_bad_tool_input_is_returned_as_error_not_crash():
    responses = [_resp(_tool(1, "read_file", path="../../etc/passwd")), _resp(_tool(2, "finish", summary="x"))]
    run, messages = _run(responses)
    err = messages.calls[1]["messages"][-1]["content"][0]
    assert err["is_error"] is True and "not allowed" in err["content"]
    assert run.status == "failed"  # finished without a passing test run


def test_refusal_marks_run_as_error():
    run, _ = _run([_resp(NS(type="text", text=""), stop="refusal")])
    assert run.status == "error" and "declined" in run.error


@pytest.mark.parametrize("limit", [2])
def test_step_limit(limit):
    sample = load_samples()["calculator"]
    responses = [_resp(_tool(i, "list_files")) for i in range(5)]
    brain = AnthropicBrain("claude-opus-5-5", client=FakeClient(responses))
    ws = Workspace.from_directory(sample.repo_dir)
    run = Run(task="t", mode="claude", source="calculator")
    run_agent(run, ws, brain, max_steps=limit)
    ws.cleanup()
    assert run.status == "failed" and "limit" in run.summary
