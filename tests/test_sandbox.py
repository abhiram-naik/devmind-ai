import pytest

from devmind.sandbox import run_tests


def _repo(tmp_path, test_body: str):
    repo = tmp_path / "repo"
    repo.mkdir()
    (repo / "test_x.py").write_text(test_body)
    return repo


def test_counts_passes_and_failures(tmp_path):
    repo = _repo(tmp_path, "def test_a():\n    assert True\n\ndef test_b():\n    assert 1 == 2\n")
    res = run_tests(repo, timeout_s=30)
    assert (res.passed, res.failed) == (1, 1)
    assert not res.ok
    assert "FAILED test_x.py::test_b" in res.output


def test_all_passing_is_ok(tmp_path):
    res = run_tests(_repo(tmp_path, "def test_a():\n    assert True\n"), timeout_s=30)
    assert res.ok and res.passed == 1


def test_infinite_loop_times_out(tmp_path):
    res = run_tests(_repo(tmp_path, "def test_spin():\n    while True:\n        pass\n"), timeout_s=3)
    assert res.timed_out and not res.ok


def test_child_does_not_see_secrets(tmp_path, monkeypatch):
    monkeypatch.setenv("ANTHROPIC_API_KEY", "sk-should-not-leak")
    body = "import os\n\ndef test_env():\n    assert 'ANTHROPIC_API_KEY' not in os.environ\n"
    assert run_tests(_repo(tmp_path, body), timeout_s=30).ok


@pytest.mark.skipif(not hasattr(__import__("os"), "setsid"), reason="POSIX only")
def test_memory_limit(tmp_path):
    body = "def test_big():\n    b = bytearray(2_000 * 1024 * 1024)\n    assert b\n"
    res = run_tests(_repo(tmp_path, body), timeout_s=30, memory_mb=512)
    assert not res.ok


def test_killed_by_limit_counts_as_timeout(tmp_path):
    # On a busy CI machine the kernel's CPU limit can kill pytest before our wall-clock timeout fires.
    body = "import os, signal\n\ndef test_die():\n    os.kill(os.getpid(), signal.SIGKILL)\n"
    res = run_tests(_repo(tmp_path, body), timeout_s=30)
    assert res.timed_out and not res.ok and res.exit_code == -9
