"""Keep the synthetic container test entry point aligned with the repository."""

import json
from pathlib import Path

import pytest

pytestmark = [pytest.mark.ci_lint]


def test_container_default_selects_existing_synthetic_tests() -> None:
    root = Path(__file__).resolve().parents[1]
    dockerfile = (root / "Dockerfile").read_text(encoding="utf-8")
    command = next(
        line.removeprefix("CMD ") for line in dockerfile.splitlines() if line.startswith("CMD ")
    )
    args = json.loads(command)
    assert args[:5] == ["python", "-I", "-B", "-m", "pytest"]
    tests = [arg for arg in args if arg.startswith("tests/")]
    assert tests
    assert all((root / test).is_file() for test in tests)
    assert "PYTHONPATH" not in dockerfile


def test_container_context_excludes_local_state() -> None:
    root = Path(__file__).resolve().parents[1]
    ignores = (root / ".dockerignore").read_text(encoding="utf-8").splitlines()
    assert "**" in ignores
    assert "**/.git/" in ignores
    assert "**/.venv/" in ignores
    assert "**/build/" in ignores
