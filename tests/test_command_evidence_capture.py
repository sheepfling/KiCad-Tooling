"""Timeout outcomes stay distinct across subprocess evidence producers."""

from __future__ import annotations

import subprocess
from collections.abc import Callable
from pathlib import Path
from typing import NoReturn

import pytest

from kicad_tooling.hwrepo import (
    contract_coach,
    native_command,
    project_tests,
    project_verification_native,
    releasing,
    three_d,
)
from kicad_tooling.hwrepo.command_evidence_models import CommandEvidence
from kicad_tooling.hwrepo.contracts import read_model
from kicad_tooling.hwrepo.discovery import load_registry
from tests.support import initialize_git


def _raise_timeout(*_args: object, **_kwargs: object) -> NoReturn:
    raise _TIMEOUT


_TIMEOUT = subprocess.TimeoutExpired(
    "synthetic-tool", 12, output=b"partial stdout", stderr="partial stderr"
)


@pytest.mark.parametrize(
    "run",
    (
        lambda root: contract_coach.run_command(root, ("synthetic-tool",), timeout=12),
        lambda root: project_verification_native.run_command(root, ("synthetic-tool",), timeout=12),
        lambda root: three_d._command(root, ("synthetic-tool",), timeout=12),
        lambda root: project_tests._run_suite(root, root / "tests"),
    ),
    ids=("contract-coach", "project-verification", "three-d", "project-tests"),
)
def test_timeout_aware_services_share_partial_output_capture(
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
    run: Callable[[Path], CommandEvidence],
) -> None:
    monkeypatch.setattr(subprocess, "run", _raise_timeout)

    evidence = run(tmp_path)

    assert evidence.returncode == 124
    assert evidence.stdout == "partial stdout"
    assert evidence.stderr == "partial stderr"
    assert evidence.error


def test_native_export_timeout_writes_distinct_command_receipt(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    output = tmp_path / "receipt"
    output.mkdir()
    timeout = subprocess.TimeoutExpired(
        ("kicad-cli", "version"),
        180,
        output=b"starting export",
        stderr=b"still running",
    )

    def fail_run(*_args: object, **_kwargs: object) -> NoReturn:
        raise timeout

    monkeypatch.setattr(subprocess, "run", fail_run)

    evidence = native_command.execute(("kicad-cli", "version"), tmp_path, output, "version")
    receipt = read_model(output / "version.command.json", CommandEvidence)

    assert evidence == receipt
    assert receipt.returncode == 124
    assert receipt.stdout == "starting export"
    assert receipt.stderr == "still running"
    assert "timed out" in (receipt.error or "").lower()


def test_native_export_startup_failure_stays_separate_from_timeout(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    output = tmp_path / "receipt"
    output.mkdir()

    def fail_to_start(*_args: object, **_kwargs: object) -> NoReturn:
        raise OSError("synthetic executable missing")

    monkeypatch.setattr(subprocess, "run", fail_to_start)
    evidence = native_command.execute(("missing-tool",), tmp_path, output, "version")
    receipt = read_model(output / "version.command.json", CommandEvidence)

    assert evidence == receipt
    assert receipt.returncode == 127
    assert receipt.stdout == ""
    assert receipt.stderr == ""
    assert receipt.error == "synthetic executable missing"


@pytest.mark.template_checkout
def test_release_container_timeout_preserves_streams_in_failure_receipt(
    hosted_reference_root: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    root = hosted_reference_root
    initialize_git(root)
    project = load_registry(root).projects[0]
    output = root / "build/releases/timeout/native" / project.id
    timeout = subprocess.TimeoutExpired(
        ("docker", "run"), 600, output=b"container started", stderr=b"container stalled"
    )

    def fail_run(*_args: object, **_kwargs: object) -> NoReturn:
        raise timeout

    monkeypatch.setattr(subprocess, "run", fail_run)

    with pytest.raises(ValueError, match="Pinned container failed"):
        releasing.run_native(root, project, output, None, Path(".venv"))

    receipt = read_model(output.parent / f"{project.id}.container.command.json", CommandEvidence)
    assert receipt.returncode == 124
    assert receipt.stdout == "container started"
    assert receipt.stderr == "container stalled"
