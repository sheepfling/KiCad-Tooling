"""Guard the source-bound simulator lifecycle and its no-run states."""

from __future__ import annotations

from pathlib import Path
from typing import Any, cast
from unittest.mock import patch

import pytest
from pydantic import ValidationError

from kicad_tooling.hwrepo.command_evidence_models import CommandEvidence
from kicad_tooling.hwrepo.electrical_simulation_evaluation import (
    ElectricalSimulationEvaluation,
    ElectricalSimulationEvaluationRequest,
    evaluate_electrical_simulations,
)
from kicad_tooling.hwrepo.electrical_simulation_evidence import (
    SimulationCaseExecution,
    SimulationCaseResult,
    SimulationVersionObserved,
    SimulationVersionUnavailable,
)
from kicad_tooling.hwrepo.electrical_simulation_models import (
    SimulationMeasure,
    TransientAnalysis,
)
from kicad_tooling.hwrepo.models import ElectricalCheck
from kicad_tooling.hwrepo.spice import SimulatorVersionMismatch, run_case

pytestmark = pytest.mark.architecture

PROJECT_ID = "controller"
SOURCE_HASHES = {"projects/controller/controller.kicad_sch": "a" * 64}


def _case(
    *,
    source_hashes: dict[str, str] | None = None,
    model_hashes: dict[str, str] | None = None,
) -> TransientAnalysis:
    return TransientAnalysis(
        id="startup",
        basis="Reviewed startup response",
        deck="projects/controller/startup.cir",
        model_sha256=model_hashes or {"projects/controller/startup.cir": "b" * 64},
        source_sha256=source_hashes or SOURCE_HASHES,
        measures=(
            SimulationMeasure(
                id="vout",
                expression="V(out)",
                statistic="max",
                unit="V",
                start=0,
                stop=1,
                minimum=4.5,
            ),
        ),
        step_s=0.1,
        stop_s=1,
    )


def _request(
    *cases: TransientAnalysis, source_hashes: dict[str, str] | None = None
) -> ElectricalSimulationEvaluationRequest:
    return ElectricalSimulationEvaluationRequest(
        project_id=PROJECT_ID,
        root=Path("/workspace/project"),
        output=Path("/workspace/project/build/electrical/run"),
        ngspice="ngspice",
        expected_version="47",
        source_sha256=source_hashes or SOURCE_HASHES,
        cases=cases,
    )


def _execution(
    case: TransientAnalysis,
    checks: tuple[ElectricalCheck, ...],
    *,
    stdout: str = "",
) -> SimulationCaseExecution:
    case_directory = _request(case).output / case.id
    deck_file = case_directory / "simulation.cir"
    return SimulationCaseExecution(
        case=case,
        case_directory=case_directory,
        deck_file=deck_file,
        command_file=case_directory / "ngspice.command.json",
        waveform_file=case_directory / "waveforms.raw",
        command=CommandEvidence(
            argv=("ngspice", "-n", "-b", str(deck_file)),
            started_utc="2026-10-31T00:00:00Z",
            returncode=0,
            stdout=stdout,
        ),
        checks=checks,
    )


def _command(*, stdout: str = "", returncode: int = 0) -> CommandEvidence:
    return CommandEvidence(
        argv=("ngspice", "--version"),
        started_utc="2026-10-31T00:00:00Z",
        returncode=returncode,
        stdout=stdout,
    )


def test_no_cases_are_explicitly_not_requested_and_run_no_commands() -> None:
    with (
        patch("kicad_tooling.hwrepo.electrical_simulation_evaluation.simulator_version") as version,
        patch("kicad_tooling.hwrepo.electrical_simulation_evaluation.execute_case") as execute_case,
    ):
        result = evaluate_electrical_simulations(_request())

    assert result.version.state == "NOT_REQUESTED"
    assert result.cases == ()
    version.assert_not_called()
    execute_case.assert_not_called()


def test_case_request_must_match_the_current_design_source_hashes() -> None:
    case = _case().model_copy(
        update={"source_sha256": {"projects/controller/old.kicad_sch": "c" * 64}}
    )

    with pytest.raises(ValidationError, match="stale or incomplete reviewed design source hashes"):
        _request(case)


def test_simulation_case_and_request_digest_indexes_are_immutable_snapshots() -> None:
    source_hashes = dict(SOURCE_HASHES)
    model_hashes = {"projects/controller/startup.cir": "b" * 64}
    case = _case(source_hashes=source_hashes, model_hashes=model_hashes)
    source_inventory = dict(SOURCE_HASHES)
    request = _request(case, source_hashes=source_inventory)

    source_hashes.clear()
    model_hashes.clear()
    source_inventory.clear()

    assert dict(case.source_sha256) == SOURCE_HASHES
    assert dict(case.model_sha256) == {"projects/controller/startup.cir": "b" * 64}
    assert dict(request.source_sha256) == SOURCE_HASHES
    assert dict(request.cases[0].source_sha256) == SOURCE_HASHES
    for inventory, key in (
        (case.source_sha256, "projects/controller/controller.kicad_sch"),
        (case.model_sha256, "projects/controller/startup.cir"),
        (request.source_sha256, "projects/controller/controller.kicad_sch"),
    ):
        with pytest.raises(TypeError):
            cast(Any, inventory)[key] = "c" * 64

    serialized = case.model_dump(mode="json")
    assert serialized["source_sha256"] == SOURCE_HASHES
    assert serialized["model_sha256"] == {"projects/controller/startup.cir": "b" * 64}
    assert TransientAnalysis.model_validate_json(case.model_dump_json()) == case


def test_wrong_simulator_version_retains_command_and_marks_each_case_not_run() -> None:
    version_command = _command(stdout="ngspice-46")
    error = SimulatorVersionMismatch("Exact ngspice 47 required; observed ('46',)", version_command)
    with (
        patch(
            "kicad_tooling.hwrepo.electrical_simulation_evaluation.simulator_version",
            side_effect=error,
        ),
        patch("kicad_tooling.hwrepo.electrical_simulation_evaluation.execute_case") as execute_case,
    ):
        result = evaluate_electrical_simulations(_request(_case()))

    assert isinstance(result.version, SimulationVersionUnavailable)
    assert result.version.command == version_command
    assert result.version.observed_versions == ("46",)
    assert [(row.checks[0].id, row.checks[0].status) for row in result.cases] == [
        ("startup", "NOT_RUN")
    ]
    execute_case.assert_not_called()


def test_matching_version_runs_each_case_and_retains_its_command_and_checks() -> None:
    version_command = _command(stdout="ngspice-47")
    checks = (ElectricalCheck(id="startup/vout", status="PASS", detail="Within limit."),)
    case = _case()
    execution = _execution(case, checks, stdout="check0 = 4.95")
    with (
        patch(
            "kicad_tooling.hwrepo.electrical_simulation_evaluation.simulator_version",
            return_value=version_command,
        ),
        patch(
            "kicad_tooling.hwrepo.electrical_simulation_evaluation.execute_case",
            return_value=execution,
        ) as execute_case,
    ):
        result = evaluate_electrical_simulations(_request(case))

    assert isinstance(result.version, SimulationVersionObserved)
    assert result.version.command == version_command
    assert result.version.observed_versions == ("47",)
    assert result.cases[0].case == case
    assert result.cases[0].execution == execution
    assert result.cases[0].command == execution.command
    assert result.cases[0].checks == checks
    execute_case.assert_called_once()


def test_case_preparation_error_is_scoped_to_that_case() -> None:
    with (
        patch(
            "kicad_tooling.hwrepo.electrical_simulation_evaluation.simulator_version",
            return_value=_command(stdout="ngspice-47"),
        ),
        patch(
            "kicad_tooling.hwrepo.electrical_simulation_evaluation.execute_case",
            side_effect=ValueError("Stale reviewed model hash"),
        ),
    ):
        result = evaluate_electrical_simulations(_request(_case()))

    assert result.cases[0].command is None
    assert [(row.id, row.status, row.detail) for row in result.cases[0].checks] == [
        ("startup", "FAIL", "Stale reviewed model hash")
    ]


def test_execution_keeps_case_checks_and_generated_artifact_paths_bound() -> None:
    case = _case()
    checks = (ElectricalCheck(id="startup/vout", status="PASS", detail="Within limit."),)
    execution = _execution(case, checks)
    result = SimulationCaseResult.from_execution(PROJECT_ID, execution)

    assert execution.case == case
    assert execution.case_directory == Path("/workspace/project/build/electrical/run/startup")
    assert execution.deck_file == execution.case_directory / "simulation.cir"
    assert execution.command_file == execution.case_directory / "ngspice.command.json"
    assert execution.waveform_file == execution.case_directory / "waveforms.raw"
    assert result.project_id == PROJECT_ID
    assert result.case == execution.case
    assert result.checks == execution.checks
    assert result.execution == execution
    assert result.command == execution.command

    with pytest.raises(ValidationError, match="exact executed case and checks"):
        SimulationCaseResult(
            project_id=PROJECT_ID,
            case=case.model_copy(update={"basis": "Different source basis"}),
            execution=execution,
            checks=execution.checks,
        )

    with pytest.raises(ValidationError, match="generated deck"):
        SimulationCaseExecution.model_validate(
            {
                **execution.model_dump(),
                "command": _command(),
            }
        )

    with pytest.raises(ValidationError, match="belong to their authored case"):
        _execution(case, (ElectricalCheck(id="other/vout", status="PASS", detail="Wrong case."),))


def test_case_executable_must_match_the_version_probe_executable() -> None:
    case = _case()
    checks = (ElectricalCheck(id="startup/vout", status="PASS", detail="Within limit."),)
    execution = _execution(case, checks)
    mismatched_execution = SimulationCaseExecution.model_validate(
        {
            **execution.model_dump(),
            "command": execution.command.model_copy(
                update={
                    "argv": (
                        "/different/ngspice",
                        "-n",
                        "-b",
                        str(execution.deck_file),
                    )
                }
            ),
        }
    )
    result = SimulationCaseResult.from_execution(PROJECT_ID, mismatched_execution)
    version = SimulationVersionObserved(
        project_id=PROJECT_ID,
        expected_version="47",
        observed_versions=("47",),
        command=_command(stdout="ngspice-47"),
    )

    with pytest.raises(ValidationError, match="reviewed executable"):
        ElectricalSimulationEvaluation(project_id=PROJECT_ID, version=version, cases=(result,))


def test_run_case_keeps_the_legacy_tuple_adapter(tmp_path: Path) -> None:
    output = tmp_path / "run"
    output.mkdir()
    case = _case()

    def timeout_receipt(directory: Path, argv: tuple[str, ...], *, timeout: int) -> CommandEvidence:
        assert directory == output / case.id
        assert timeout == 120
        return CommandEvidence(
            argv=argv,
            started_utc="2026-10-31T00:00:00Z",
            returncode=124,
            error="Timed out",
        )

    with (
        patch("kicad_tooling.hwrepo.spice.simulation_deck", return_value="* test deck\n"),
        patch("kicad_tooling.hwrepo.spice.run_command", side_effect=timeout_receipt),
    ):
        result = run_case(tmp_path, output, "ngspice", case)

    assert isinstance(result, tuple)
    command, checks = result
    assert command.argv[-1] == str(output / case.id / "simulation.cir")
    assert all(check.status == "FAIL" for check in checks)
    assert (output / case.id / "ngspice.command.json").is_file()


def test_simulation_owner_is_bounded_and_runner_has_no_case_predicates() -> None:
    repository_root = Path(__file__).parents[1]
    owner_path = repository_root / "kicad_tooling/hwrepo/electrical_simulation_evaluation.py"
    evidence_path = repository_root / "kicad_tooling/hwrepo/electrical_simulation_evidence.py"
    runner = (repository_root / "kicad_tooling/hwrepo/electrical_runner.py").read_text(
        encoding="utf-8"
    )
    owner = owner_path.read_text(encoding="utf-8")

    assert len(owner.splitlines()) < 500
    assert len(evidence_path.read_text(encoding="utf-8").splitlines()) < 500
    assert "ElectricalSimulationEvaluationRequest" in runner
    assert "evaluate_electrical_simulations" in runner
    assert "simulator_version(" not in runner
    assert "run_case(" not in runner
    assert "execute_case(" not in runner
    assert "electrical_runner" not in owner
    assert "execute_case(" in owner
    assert "run_case(" not in owner
