"""Retained simulator replay rechecks exact version and artifact identity."""

from __future__ import annotations

import json

import pytest

from kicad_tooling.hwrepo.evidence import digest
from tests.electrical_evidence_support import (
    ElectricalEvidenceWorkspace,
)
from tests.electrical_evidence_support import (
    electrical_evidence_workspace as _electrical_evidence_workspace_fixture,  # noqa: F401  # pyright: ignore[reportUnusedImport]
)

pytestmark = [pytest.mark.evidence_lint, pytest.mark.slow, pytest.mark.template_checkout]


def _replace_recorded_command(
    workspace: ElectricalEvidenceWorkspace, name: str, argv: list[str]
) -> None:
    command_path = (
        workspace.output / "ngspice-version.command.json"
        if name == "version"
        else workspace.output / name / "ngspice.command.json"
    )
    command = json.loads(command_path.read_text())
    command["argv"] = argv
    command_path.write_text(json.dumps(command))

    report = json.loads(workspace.path.read_text())
    report["commands"][name] = command
    relative_path = command_path.relative_to(workspace.output).as_posix()
    report["artifacts_sha256"][relative_path] = digest(command_path)
    workspace.path.write_text(json.dumps(report))


def test_retained_simulator_version_must_match_reviewed_exact_version(
    electrical_evidence_workspace: ElectricalEvidenceWorkspace,
) -> None:
    workspace = electrical_evidence_workspace
    command_path = workspace.output / "ngspice-version.command.json"
    command = json.loads(command_path.read_text())
    command["stdout"] = "ngspice-48"
    command_path.write_text(json.dumps(command))

    report = json.loads(workspace.path.read_text())
    report["commands"]["version"] = command
    report["artifacts_sha256"]["ngspice-version.command.json"] = digest(command_path)
    workspace.path.write_text(json.dumps(report))

    with pytest.raises(ValueError, match="exact simulator version probe"):
        workspace.verify()


def test_retained_simulator_version_must_use_exact_version_argv(
    electrical_evidence_workspace: ElectricalEvidenceWorkspace,
) -> None:
    workspace = electrical_evidence_workspace
    command = json.loads((workspace.output / "ngspice-version.command.json").read_text())

    _replace_recorded_command(workspace, "version", [*command["argv"], "--verbose"])

    with pytest.raises(ValueError, match="exact --version invocation"):
        workspace.verify()


def test_retained_case_must_use_exact_generated_deck_invocation(
    electrical_evidence_workspace: ElectricalEvidenceWorkspace,
) -> None:
    workspace = electrical_evidence_workspace
    report = json.loads(workspace.path.read_text())
    case_id = next(name for name in report["commands"] if name != "version")
    command = json.loads((workspace.output / case_id / "ngspice.command.json").read_text())

    _replace_recorded_command(
        workspace,
        case_id,
        [command["argv"][0], "-n", "--batch", command["argv"][-1]],
    )

    with pytest.raises(ValueError, match="generated deck"):
        workspace.verify()


def test_retained_case_must_use_the_versioned_simulator_executable(
    electrical_evidence_workspace: ElectricalEvidenceWorkspace,
) -> None:
    workspace = electrical_evidence_workspace
    command = json.loads((workspace.output / "ngspice-version.command.json").read_text())
    _replace_recorded_command(
        workspace,
        "version",
        ["/different/ngspice", *command["argv"][1:]],
    )

    with pytest.raises(ValueError, match="generated deck"):
        workspace.verify()


def test_retained_report_must_name_the_directory_holding_its_artifacts(
    electrical_evidence_workspace: ElectricalEvidenceWorkspace,
) -> None:
    workspace = electrical_evidence_workspace
    report = json.loads(workspace.path.read_text())
    report["run_directory"] = str(workspace.output.parent / "different-run")
    workspace.path.write_text(json.dumps(report))

    with pytest.raises(ValueError, match="different receipt directory"):
        workspace.verify()
