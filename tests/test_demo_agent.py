import pytest

from devmind.agent import run_agent
from devmind.llm.demo_brain import DemoBrain
from devmind.runs import Run
from devmind.samples import load_samples
from devmind.workspace import Workspace

SAMPLES = load_samples()


def test_samples_are_loaded():
    assert set(SAMPLES) == {"calculator", "inventory", "textstats"}


@pytest.mark.parametrize("sample_id", sorted(SAMPLES))
def test_demo_run_fixes_the_sample(sample_id):
    sample = SAMPLES[sample_id]
    ws = Workspace.from_directory(sample.repo_dir)
    run = Run(task=sample.task, mode="demo", source=sample_id)
    try:
        run_agent(run, ws, DemoBrain(sample.demo))
    finally:
        ws.cleanup()

    assert run.status == "succeeded", run.summary
    assert run.tests_before and not run.tests_before["ok"], "sample should start with failing tests"
    assert run.tests_after and run.tests_after["ok"] and run.tests_after["failed"] == 0
    assert run.plan == sample.demo["plan"]
    assert run.diff.startswith("--- a/")
    assert not any(f.startswith("tests/") for f in run.changed_files), "the agent must not edit tests"
    assert "Final test run:" in run.summary
    tool_events = [e for e in run.events if e["type"] == "tool"]
    assert tool_events[0]["tool"] == "update_plan" and tool_events[-1]["tool"] == "finish"
    assert not any(e["is_error"] for e in tool_events)


def test_sample_source_is_never_modified():
    sample = SAMPLES["calculator"]
    before = (sample.repo_dir / "calc.py").read_text()
    ws = Workspace.from_directory(sample.repo_dir)
    run_agent(Run(task="t", mode="demo", source="calculator"), ws, DemoBrain(sample.demo))
    ws.cleanup()
    assert (sample.repo_dir / "calc.py").read_text() == before


def test_demo_reports_a_failed_edit_honestly():
    sample = SAMPLES["calculator"]
    script = dict(sample.demo)
    script["edits"] = [{**script["edits"][0], "old_str": "this text is not in the file"}]
    ws = Workspace.from_directory(sample.repo_dir)
    run = Run(task="t", mode="demo", source="calculator")
    run_agent(run, ws, DemoBrain(script))
    ws.cleanup()
    assert run.status == "failed"
    assert "did not apply" in run.summary
