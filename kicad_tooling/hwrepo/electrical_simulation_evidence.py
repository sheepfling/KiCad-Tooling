"""Typed simulator-version and per-case evidence retained during analysis."""

from __future__ import annotations

from pathlib import Path
from typing import Annotated, Literal, TypeAlias

from pydantic import Field, model_validator

from .command_evidence_models import CommandEvidence
from .electrical_report_models import ElectricalCheck
from .electrical_simulation_models import SimulationCase
from .model_primitives import Identifier, NonEmptyText, StrictModel


def simulator_version_executable(command: CommandEvidence) -> NonEmptyText:
    """Return the executable only for the exact simulator version invocation."""
    if len(command.argv) != 2 or command.argv[1] != "--version":
        raise ValueError("Simulator version command must be the exact --version invocation")
    return command.argv[0]


def require_simulation_case_invocation(
    command: CommandEvidence,
    *,
    deck_file: Path,
    expected_executable: NonEmptyText | None = None,
) -> None:
    """Require a case command to run the exact generated deck with simulator flags."""
    argv = command.argv
    if (
        len(argv) != 4
        or argv[1:3] != ("-n", "-b")
        or argv[3] != str(deck_file)
        or (expected_executable is not None and argv[0] != expected_executable)
    ):
        raise ValueError(
            "Simulation command must invoke the generated deck with the reviewed executable and flags"
        )


class SimulationVersionNotRequested(StrictModel):
    """No simulation cases required a simulator-version capture."""

    state: Literal["NOT_REQUESTED"] = "NOT_REQUESTED"
    project_id: Identifier


class SimulationVersionUnavailable(StrictModel):
    """Simulator version capture ran but did not establish the requested version."""

    state: Literal["UNAVAILABLE"] = "UNAVAILABLE"
    project_id: Identifier
    expected_version: NonEmptyText
    reason: NonEmptyText
    command: CommandEvidence | None = None
    observed_versions: tuple[NonEmptyText, ...] = ()

    @model_validator(mode="after")
    def unavailable_version_was_not_observed(self) -> SimulationVersionUnavailable:
        if self.command is not None:
            simulator_version_executable(self.command)
        if (
            self.command is not None
            and self.command.returncode == 0
            and self.command.error is None
            and self.expected_version in self.observed_versions
        ):
            raise ValueError("A successfully observed simulator version cannot be unavailable")
        return self


class SimulationVersionObserved(StrictModel):
    """Exact requested simulator version and its successful command receipt."""

    state: Literal["OBSERVED"] = "OBSERVED"
    project_id: Identifier
    expected_version: NonEmptyText
    observed_versions: tuple[NonEmptyText, ...]
    command: CommandEvidence

    @model_validator(mode="after")
    def command_proves_expected_version(self) -> SimulationVersionObserved:
        simulator_version_executable(self.command)
        if self.command.returncode != 0 or self.command.error is not None:
            raise ValueError("Observed simulator version needs a successful command")
        if self.expected_version not in self.observed_versions:
            raise ValueError("Observed simulator version does not match the reviewed version")
        return self


SimulationVersionEvidence: TypeAlias = Annotated[
    SimulationVersionNotRequested | SimulationVersionUnavailable | SimulationVersionObserved,
    Field(discriminator="state"),
]


def _validate_case_checks(case: SimulationCase, checks: tuple[ElectricalCheck, ...]) -> None:
    if not checks:
        raise ValueError("A simulation case result must retain at least one check")
    if any(check.id != case.id and not check.id.startswith(f"{case.id}/") for check in checks):
        raise ValueError("Simulation checks must belong to their authored case")


class SimulationCaseExecution(StrictModel):
    """One executed case with its authored inputs and generated-file locations."""

    case: SimulationCase
    case_directory: Path
    deck_file: Path
    command_file: Path
    waveform_file: Path
    command: CommandEvidence
    checks: tuple[ElectricalCheck, ...]

    @model_validator(mode="after")
    def execution_paths_and_checks_match_case(self) -> SimulationCaseExecution:
        expected_paths = {
            "deck_file": self.case_directory / "simulation.cir",
            "command_file": self.case_directory / "ngspice.command.json",
            "waveform_file": self.case_directory / "waveforms.raw",
        }
        if self.case_directory.name != self.case.id:
            raise ValueError("Simulation output directory must match the authored case ID")
        for field, expected in expected_paths.items():
            if getattr(self, field) != expected:
                raise ValueError(f"{field} must resolve under the authored case directory")
        require_simulation_case_invocation(self.command, deck_file=self.deck_file)
        _validate_case_checks(self.case, self.checks)
        return self


class SimulationCaseResult(StrictModel):
    """One source-bound authored case and its command/check outcome."""

    project_id: Identifier
    case: SimulationCase
    execution: SimulationCaseExecution | None
    checks: tuple[ElectricalCheck, ...]

    @property
    def command(self) -> CommandEvidence | None:
        """Compatibility view of the command retained by a completed execution."""
        return self.execution.command if self.execution is not None else None

    @model_validator(mode="after")
    def checks_belong_to_case(self) -> SimulationCaseResult:
        _validate_case_checks(self.case, self.checks)
        if self.execution is not None and (
            self.execution.case != self.case or self.execution.checks != self.checks
        ):
            raise ValueError("Simulation result must retain its exact executed case and checks")
        return self

    @classmethod
    def from_execution(
        cls, project_id: Identifier, execution: SimulationCaseExecution
    ) -> SimulationCaseResult:
        """Keep the typed execution attached while adding its evaluation project identity."""
        return cls(
            project_id=project_id,
            case=execution.case,
            execution=execution,
            checks=execution.checks,
        )


class ElectricalSimulationEvaluation(StrictModel):
    """Typed simulator lifecycle result before public checks and commands are assembled."""

    project_id: Identifier
    version: SimulationVersionEvidence
    cases: tuple[SimulationCaseResult, ...]

    @model_validator(mode="after")
    def version_and_case_states_agree(self) -> ElectricalSimulationEvaluation:
        version: SimulationVersionEvidence = self.version
        if version.project_id != self.project_id or any(
            result.project_id != self.project_id for result in self.cases
        ):
            raise ValueError("Simulation evidence and cases belong to another project")
        case_ids = [result.case.id.casefold() for result in self.cases]
        if len(set(case_ids)) != len(case_ids):
            raise ValueError("Simulation evaluation contains duplicate case IDs")
        if isinstance(version, SimulationVersionNotRequested):
            if self.cases:
                raise ValueError("Unrequested simulator evidence cannot contain case results")
        elif not self.cases:
            raise ValueError("Requested simulator evidence must retain its case results")
        if isinstance(version, SimulationVersionObserved):
            executable = simulator_version_executable(version.command)
            for result in self.cases:
                if result.execution is not None:
                    require_simulation_case_invocation(
                        result.execution.command,
                        deck_file=result.execution.deck_file,
                        expected_executable=executable,
                    )
        if isinstance(version, SimulationVersionUnavailable) and any(
            result.command is not None or any(check.status != "NOT_RUN" for check in result.checks)
            for result in self.cases
        ):
            raise ValueError("Unavailable simulator version must leave all cases not run")
        return self
