"""Keep a verified electrical model tied to the bytes parsed from it."""

from __future__ import annotations

from pathlib import Path
from typing import Literal

import pytest
from pydantic import BaseModel

from kicad_tooling.hwrepo import electrical_artifact_access
from kicad_tooling.hwrepo.electrical_report_models import ElectricalAnalysisReport
from kicad_tooling.hwrepo.evidence import digest_bytes


class _Requirement(BaseModel):
    mode: Literal["required", "pending"]


def test_model_digest_and_value_share_the_same_captured_bytes(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    path = tmp_path / "requirements.json"
    original = b'{"mode":"required"}\n'
    replacement = b'{"mode":"pending"}\n'
    path.write_bytes(original)
    stable_read = electrical_artifact_access.read_regular_bytes

    def read_then_replace(selected: Path):
        captured = stable_read(selected)
        selected.write_bytes(replacement)
        return captured

    monkeypatch.setattr(electrical_artifact_access, "read_regular_bytes", read_then_replace)

    artifact = electrical_artifact_access.read_verified_electrical_model(
        path, digest_bytes(original), _Requirement
    )

    assert artifact.sha256 == digest_bytes(original)
    assert artifact.model.mode == "required"
    assert path.read_bytes() == replacement


def test_verified_model_rejects_bytes_that_do_not_match_the_receipt(tmp_path: Path) -> None:
    path = tmp_path / "requirements.json"
    expected = b'{"mode":"required"}\n'
    path.write_bytes(b'{"mode":"pending"}\n')

    with pytest.raises(ValueError, match="changed or is missing"):
        electrical_artifact_access.read_verified_electrical_model(
            path, digest_bytes(expected), _Requirement
        )


def test_electrical_report_directory_identity_survives_checkout_relocation(
    tmp_path: Path,
) -> None:
    original_root = tmp_path / "original"
    restored_root = tmp_path / "restored"
    relative_directory = "build/electrical/controller-run"
    original_directory = original_root / relative_directory
    restored_directory = restored_root / relative_directory
    original_directory.mkdir(parents=True)
    restored_directory.mkdir(parents=True)
    report = ElectricalAnalysisReport(
        project_id="controller",
        status="PASS",
        run_directory=str(original_directory),
        repository_receipt_directory=relative_directory,
        checks=(),
    )

    electrical_artifact_access.require_electrical_report_directory(
        original_root,
        original_directory,
        report,
    )
    electrical_artifact_access.require_electrical_report_directory(
        restored_root,
        restored_directory,
        report,
    )
    with pytest.raises(ValueError, match="different receipt directory"):
        electrical_artifact_access.require_electrical_report_directory(
            restored_root,
            restored_root / "build/electrical/other-run",
            report,
        )
