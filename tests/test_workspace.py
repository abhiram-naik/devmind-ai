import io
import os
import zipfile

import pytest

from devmind.workspace import Workspace, WorkspaceError


@pytest.fixture
def ws(tmp_path):
    src = tmp_path / "src"
    (src / "pkg").mkdir(parents=True)
    (src / "pkg" / "a.py").write_text("x = 1\ny = 2\n")
    (src / "README.md").write_text("hello\n")
    (src / "__pycache__").mkdir()
    (src / "__pycache__" / "junk.pyc").write_bytes(b"\0")
    w = Workspace.from_directory(src)
    yield w
    w.cleanup()


def test_copy_ignores_caches_and_lists_files(ws):
    assert ws.iter_files() == ["README.md", "pkg/a.py"]


@pytest.mark.parametrize("bad", ["../secret", "/etc/passwd", "pkg/../../x", "C:/windows"])
def test_rejects_paths_outside_workspace(ws, bad):
    with pytest.raises(WorkspaceError):
        ws.resolve(bad)


def test_rejects_symlinks(ws, tmp_path):
    outside = tmp_path / "outside.txt"
    outside.write_text("secret")
    os.symlink(outside, ws.root / "link.txt")
    with pytest.raises(WorkspaceError):
        ws.read_file("link.txt")


def test_read_file_has_line_numbers(ws):
    assert ws.read_file("pkg/a.py").splitlines()[1] == "   2 | y = 2"


def test_edit_requires_unique_match(ws):
    ws.write_file("dup.py", "a\na\n")
    with pytest.raises(WorkspaceError, match="2 times"):
        ws.edit_file("dup.py", "a", "b")
    with pytest.raises(WorkspaceError, match="not found"):
        ws.edit_file("dup.py", "zzz", "b")


def test_diff_shows_edits_and_new_files(ws):
    ws.edit_file("pkg/a.py", "y = 2", "y = 3")
    ws.write_file("new.txt", "brand new\n")
    diff = ws.diff()
    assert "-y = 2" in diff and "+y = 3" in diff
    assert "+++ b/new.txt" in diff
    assert ws.changed_files() == ["new.txt", "pkg/a.py"]


def test_search_finds_matches(ws):
    assert "pkg/a.py:2: y = 2" in ws.search(r"y\s*=")
    assert ws.search("nothing-here") == "no matches"


def _zip(entries: dict[str, str]) -> bytes:
    buf = io.BytesIO()
    with zipfile.ZipFile(buf, "w") as zf:
        for name, content in entries.items():
            zf.writestr(name, content)
    return buf.getvalue()


def test_zip_strips_single_top_folder():
    w = Workspace.from_zip(_zip({"proj-main/a.py": "1", "proj-main/t/b.py": "2"}), 10_000, 10)
    try:
        assert w.iter_files() == ["a.py", "t/b.py"]
    finally:
        w.cleanup()


def test_zip_slip_is_rejected():
    with pytest.raises(WorkspaceError, match="unsafe"):
        Workspace.from_zip(_zip({"../evil.py": "x", "ok.py": "y"}), 10_000, 10)


def test_zip_limits():
    with pytest.raises(WorkspaceError, match="larger"):
        Workspace.from_zip(b"x" * 101, 100, 10)
    with pytest.raises(WorkspaceError, match="more than"):
        Workspace.from_zip(_zip({f"f{i}.py": "" for i in range(5)}), 10_000, 3)
    with pytest.raises(WorkspaceError, match="valid zip"):
        Workspace.from_zip(b"not a zip", 10_000, 3)
