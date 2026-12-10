"""Project-authored transient threshold-delay checks."""

from __future__ import annotations

import hashlib
from pathlib import Path

import pytest
from pydantic import TypeAdapter, ValidationError

from kicad_tooling.hwrepo.command_evidence_models import CommandEvidence
from kicad_tooling.hwrepo.electrical_simulation_models import (
    SimulationCase,
    SimulationMeasure,
    TransientAnalysis,
    TransientDelayMeasure,
    TransientThresholdCrossing,
)
from kicad_tooling.hwrepo.spice import measured_checks, simulation_deck

pytestmark = pytest.mark.power_lint

_MODEL = """synthetic staged rail timing
Vtrigger trigger 0 PULSE(0 5 1m 100u 100u 5m 10m)
Vtarget target 0 PULSE(0 3.3 2m 50u 50u 5m 10m)
.end
"""


def _delay(
    *,
    minimum_s: float | None = 0.9e-3,
    maximum_s: float | None = 1.1e-3,
    trigger_edge: str = "rise",
    target_edge: str = "rise",
) -> TransientDelayMeasure:
    return TransientDelayMeasure(
        id="rail-b-after-rail-a",
        basis="Synthetic source-backed startup interval requirement",
        trigger=TransientThresholdCrossing(
            expression="V(trigger)",
            threshold=2.5,
            unit="V",
            edge=trigger_edge,
            occurrence=1,
        ),
        target=TransientThresholdCrossing(
            expression="V(target)",
            threshold=1.65,
            unit="V",
            edge=target_edge,
            occurrence=1,
        ),
        minimum_s=minimum_s,
        maximum_s=maximum_s,
    )


def _case(root: Path, delay: TransientDelayMeasure | None = None) -> TransientAnalysis:
    model = root / "startup.cir"
    model.parent.mkdir(parents=True, exist_ok=True)
    model.write_text(_MODEL, encoding="utf-8")
    source = root / "controller.kicad_sch"
    source.write_text("synthetic schematic source\n", encoding="utf-8")
    return TransientAnalysis(
        id="startup",
        basis="Synthetic reviewed transient model and requirement",
        deck="startup.cir",
        model_sha256={"startup.cir": hashlib.sha256(model.read_bytes()).hexdigest()},
        source_sha256={"controller.kicad_sch": hashlib.sha256(source.read_bytes()).hexdigest()},
        measures=(
            SimulationMeasure(
                id="target-maximum",
                expression="V(target)",
                statistic="max",
                unit="V",
                start=0.0,
                stop=5e-3,
                maximum=3.4,
            ),
        ),
        step_s=1e-5,
        stop_s=5e-3,
        delay_measures=() if delay is None else (delay,),
    )


def _command(stdout: str) -> CommandEvidence:
    return CommandEvidence(
        argv=("ngspice", "-n", "-b", "synthetic.cir"),
        started_utc="fixture",
        returncode=0,
        stdout=stdout,
    )


def test_transient_deck_emits_safe_repeatable_threshold_delay_command(tmp_path: Path) -> None:
    case = _case(tmp_path, _delay())

    first = simulation_deck(tmp_path, case)
    second = simulation_deck(tmp_path, case)

    assert first == second
    assert "let delay_trigger0 = V(trigger)" in first
    assert "let delay_target0 = V(target)" in first
    assert "meas tran delay0 trig delay_trigger0 val=2.5 rise=1 td=0 " in first
    assert (
        f"targ delay_target0 val={case.delay_measures[0].target.threshold:.17g} rise=1 td=0"
    ) in first
    assert ".control" in first
    assert "quit\n.endc\n.end" in first


def test_project_json_round_trips_explicit_transient_delay(tmp_path: Path) -> None:
    case = _case(tmp_path, _delay())

    restored = TypeAdapter(SimulationCase).validate_json(case.model_dump_json())

    assert restored == case


@pytest.mark.parametrize("edge", ["rise", "fall", "cross"])
def test_transient_deck_preserves_authored_crossing_direction(edge: str, tmp_path: Path) -> None:
    case = _case(tmp_path, _delay(trigger_edge=edge, target_edge=edge))

    deck = simulation_deck(tmp_path, case)
    delay = case.delay_measures[0]

    assert f"val={delay.trigger.threshold:.17g} {edge}=1 td=0" in deck
    assert f"val={delay.target.threshold:.17g} {edge}=1 td=0" in deck


@pytest.mark.parametrize("observed", [0.9e-3, 1.1e-3])
def test_transient_delay_accepts_inclusive_project_limits(observed: float, tmp_path: Path) -> None:
    case = _case(tmp_path, _delay())

    checks = measured_checks(
        case,
        _command(f"check0 = 3.3\ndelay0 = {observed:.17g} targ=0.002 trig=0.001"),
    )

    delay_check = next(check for check in checks if check.id == "startup/rail-b-after-rail-a")
    assert checks[0].id == "startup/target-maximum"
    assert checks[0].status == "PASS"
    assert delay_check.status == "PASS"
    assert delay_check.observed == observed
    assert delay_check.unit == "s"
    assert "Synthetic source-backed startup interval requirement" in delay_check.detail


@pytest.mark.parametrize(
    ("stdout", "expected"),
    [
        ("", "Missing or duplicate transient delay measurement"),
        ("delay0 = nan", "Non-finite transient delay measurement"),
        ("delay0 = 0.001\ndelay0 = 0.001", "Missing or duplicate transient delay measurement"),
    ],
)
def test_missing_duplicate_and_nonfinite_transient_delays_fail(
    stdout: str, expected: str, tmp_path: Path
) -> None:
    case = _case(tmp_path, _delay())

    checks = measured_checks(case, _command(stdout))

    delay_check = next(check for check in checks if check.id == "startup/rail-b-after-rail-a")
    assert delay_check.status == "FAIL"
    assert expected in delay_check.detail


def test_out_of_limit_or_negative_transient_delay_fails(tmp_path: Path) -> None:
    case = _case(tmp_path, _delay())
    max_only_case = _case(tmp_path / "max-only", _delay(minimum_s=None))

    late = measured_checks(case, _command("delay0 = 0.0012"))[1]
    reversed_order = measured_checks(case, _command("delay0 = -0.0001"))[1]
    reversed_order_max_only = measured_checks(max_only_case, _command("delay0 = -0.0001"))[1]

    assert late.status == "FAIL"
    assert late.observed == pytest.approx(0.0012)
    assert reversed_order.status == "FAIL"
    assert reversed_order.observed == pytest.approx(-0.0001)
    assert reversed_order_max_only.status == "FAIL"


def test_delay_contract_requires_a_bound_and_valid_edge_selectors() -> None:
    with pytest.raises(ValidationError, match="at least one acceptance limit"):
        _delay(minimum_s=None, maximum_s=None)

    raw = _delay().model_dump(mode="python")
    raw["trigger"]["edge"] = "both"
    with pytest.raises(ValidationError):
        TransientDelayMeasure.model_validate(raw)

    raw["trigger"]["edge"] = "rise"
    raw["trigger"]["expression"] = "V(trigger); quit"
    with pytest.raises(ValidationError):
        TransientDelayMeasure.model_validate(raw)

    inverted = _delay().model_dump(mode="python")
    inverted["minimum_s"] = 2e-3
    inverted["maximum_s"] = 1e-3
    with pytest.raises(ValidationError, match="minimum exceeds maximum"):
        TransientDelayMeasure.model_validate(inverted)


def test_delay_ids_are_unique_and_crossing_search_starts_before_run_stop(
    tmp_path: Path,
) -> None:
    late_raw = _delay().model_dump(mode="python")
    late_raw["target"]["after_s"] = 5e-3
    late = TransientDelayMeasure.model_validate(late_raw)
    with pytest.raises(ValidationError, match="starts at or after the run stop"):
        _case(tmp_path, late)

    with pytest.raises(ValidationError, match="measure IDs must be unique"):
        _case(tmp_path, _delay().model_copy(update={"id": "target-maximum"}))
