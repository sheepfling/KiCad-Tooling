"""Replay retained simulator artifacts against their reviewed electrical cases."""

from __future__ import annotations

from dataclasses import dataclass
from pathlib import Path

from .command_evidence_models import CommandEvidence
from .electrical_artifact_access import (
    read_electrical_artifact,
    read_electrical_artifact_model,
)
from .electrical_report_models import ElectricalAnalysisReport, ElectricalCheck
from .electrical_simulation_evidence import (
    require_simulation_case_invocation,
    simulator_version_executable,
)
from .electrical_simulation_models import SimulationCase
from .model_primitives import NonEmptyText
from .spice import (
    measured_checks,
    observed_versions,
    simulation_deck,
    waveform_checks_from_bytes,
)


@dataclass(frozen=True, slots=True)
class RetainedSimulationReplay:
    """Replayed simulator checks in the authored case and check order."""

    checks: tuple[ElectricalCheck, ...]


def replay_retained_simulation_evidence(
    *,
    root: Path,
    artifact_directory: Path,
    report: ElectricalAnalysisReport,
    expected_version: NonEmptyText,
    cases: tuple[SimulationCase, ...],
) -> RetainedSimulationReplay:
    """Verify the retained version, command, deck, and waveform for each case."""
    checks: list[ElectricalCheck] = []
    if not cases:
        return RetainedSimulationReplay(checks=())

    version = read_electrical_artifact_model(
        artifact_directory, report, "ngspice-version.command.json", CommandEvidence
    ).model
    executable = simulator_version_executable(version)
    if (
        version != report.commands["version"]
        or version.returncode != 0
        or version.error
        or expected_version not in observed_versions(version)
    ):
        raise ValueError("Electrical evidence has no successful exact simulator version probe")

    for case in cases:
        command_name = f"{case.id}/ngspice.command.json"
        command = read_electrical_artifact_model(
            artifact_directory, report, command_name, CommandEvidence
        ).model
        if command != report.commands[case.id]:
            raise ValueError(f"{case.id}: electrical command evidence differs")
        require_simulation_case_invocation(
            command,
            deck_file=artifact_directory / case.id / "simulation.cir",
            expected_executable=executable,
        )
        deck = read_electrical_artifact(artifact_directory, report, f"{case.id}/simulation.cir")
        if deck.content.decode("utf-8") != simulation_deck(root, case):
            raise ValueError(f"{case.id}: retained simulation deck differs from reviewed inputs")
        checks.extend(measured_checks(case, command))
        waveform = read_electrical_artifact(artifact_directory, report, f"{case.id}/waveforms.raw")
        checks.extend(waveform_checks_from_bytes(waveform.content, case))

    return RetainedSimulationReplay(checks=tuple(checks))
