"""Reject ambiguous native DRC command receipts."""

from pathlib import Path

import pytest

from kicad_tooling.hwrepo.command_evidence_models import CommandEvidence
from kicad_tooling.hwrepo.contracts import read_model, write_model
from kicad_tooling.hwrepo.evidence import digest
from kicad_tooling.hwrepo.native_project_validation_models import ValidationSummary
from kicad_tooling.hwrepo.pcb_drc_source_evidence import source_bound_drc_evidence
from tests.design_lint_fixtures.pcb_signal_path_source import source_bound_fixture

pytestmark = [pytest.mark.design_lint, pytest.mark.pcb_lint, pytest.mark.evidence_lint]


@pytest.mark.parametrize(
    "flags",
    [
        ("--severity-error",),
        ("--severity-warning",),
        ("--severity-exclusions",),
        ("--format", "json"),
        ("--output", "other.json"),
    ],
)
def test_ambiguous_native_command_is_rejected(tmp_path: Path, flags: tuple[str, ...]) -> None:
    config, hashes, native, *_ = source_bound_fixture(tmp_path)
    path = native / "drc.command.json"
    command = read_model(path, CommandEvidence)
    write_model(
        path, command.model_copy(update={"argv": (*command.argv[:-1], *flags, command.argv[-1])})
    )
    bind_command(native, path)
    with pytest.raises(ValueError, match="conflicting severity|ambiguous format or output"):
        source_bound_drc_evidence(tmp_path, config, hashes, native)


def bind_command(native: Path, path: Path) -> None:
    summary_path = native / "summary.json"
    summary = read_model(summary_path, ValidationSummary)
    write_model(
        summary_path,
        summary.model_copy(
            update={
                "artifacts_sha256": {**summary.artifacts_sha256, "drc.command.json": digest(path)}
            }
        ),
    )


def test_missing_violation_exit_code_flag_is_rejected(tmp_path: Path) -> None:
    config, hashes, native, *_ = source_bound_fixture(tmp_path)
    path = native / "drc.command.json"
    command = read_model(path, CommandEvidence)
    write_model(
        path,
        command.model_copy(
            update={"argv": tuple(arg for arg in command.argv if arg != "--exit-code-violations")}
        ),
    )
    bind_command(native, path)
    with pytest.raises(ValueError, match="violation exit codes"):
        source_bound_drc_evidence(tmp_path, config, hashes, native)
