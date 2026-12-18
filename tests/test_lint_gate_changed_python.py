"""Local lint preflight selects the same Python roots as hosted formatting."""

import subprocess
from pathlib import Path

import pytest

from kicad_tooling.lint_gate_changed_python import changed_lint_python_paths

pytestmark = [pytest.mark.architecture, pytest.mark.ci_lint]


def _git(root: Path, *args: str) -> None:
    subprocess.run(("git", *args), cwd=root, check=True, capture_output=True)


def test_changed_files_include_index_worktree_and_untracked(tmp_path):
    _git(tmp_path, "init", "-q", "-b", "master")
    for name in ("tests/staged.py", "scripts/new.py", "docs/example.py", "tests/note.txt"):
        path = tmp_path / name
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text("pass\n", encoding="utf-8")
    _git(tmp_path, "add", "tests/staged.py")
    (tmp_path / "tests/staged.py").write_text("x = 1\n", encoding="utf-8")
    assert changed_lint_python_paths(tmp_path) == ("scripts/new.py", "tests/staged.py")


def test_changed_symlink_is_rejected(tmp_path):
    _git(tmp_path, "init", "-q", "-b", "master")
    (tmp_path / "tests").mkdir()
    try:
        (tmp_path / "tests/link.py").symlink_to(tmp_path / "outside.py")
    except OSError:
        pytest.skip("Symlink creation is unavailable on this host")
    with pytest.raises(ValueError, match="linked outside"):
        changed_lint_python_paths(tmp_path)
