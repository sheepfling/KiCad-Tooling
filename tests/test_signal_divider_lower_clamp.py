"""Negative DC clamp current and retained evidence controls."""

from fractions import Fraction

import pytest
from pydantic import ValidationError

from kicad_tooling.hwrepo.design_lint import evaluate
from kicad_tooling.hwrepo.models import ContractCoachReport, DesignLintPolicy
from kicad_tooling.hwrepo.signal_divider_lower_clamp import (
    SignalDividerLowerClamp,
    divider_lower_clamp_current,
)
from kicad_tooling.hwrepo.signal_divider_models import SignalDividerSourceResistance
from tests.design_lint_fixtures.signal_divider import signal_divider_map, signal_divider_netlist

pytestmark = [
    pytest.mark.design_lint,
    pytest.mark.interface_lint,
    pytest.mark.design_lint_rule(rule_id="interface.signal_divider_input_range_mismatch"),
]


def test_negative_clamp_uses_source_and_receiver_extrema() -> None:
    bound = divider_lower_clamp_current(0, 220000, 33000, 1, 2, 0, 1000, 0.001, 0.3)
    assert bound == Fraction("0.001") - Fraction("0.3") / 33660 - Fraction("0.3") / 223200
    assert divider_lower_clamp_current(5, 220000, 33000, 1, 2, 0, 1000, 0, 0.3) == 0


@pytest.mark.parametrize(("limit", "violates"), [(0.001, False), (0.0001, True)])
def test_negative_clamp_report_replays(limit: float, violates: bool) -> None:
    mapping = signal_divider_map(tolerance_percents=(1, 2))
    divider = mapping.dividers[0].model_copy(
        update={
            "minimum_source_voltage_v": 0,
            "source_resistance": SignalDividerSourceResistance(
                minimum_ohms=0, maximum_ohms=1000, basis="Synthetic"
            ),
            "lower_clamp": SignalDividerLowerClamp(
                clamp_below_reference_v=0.3,
                maximum_injection_a=limit,
                basis="Synthetic negative clamp",
            ),
        }
    )
    from kicad_tooling.hwrepo.signal_divider_models import SignalDividerInputCurrent

    divider = divider.model_copy(
        update={
            "input_current": SignalDividerInputCurrent(
                minimum_a=0, maximum_a=0.001, basis="Synthetic sink"
            )
        }
    )
    report = evaluate(
        "synthetic-clamp",
        ContractCoachReport(
            status="READY_FOR_REVIEW",
            project_id="synthetic-clamp",
            observed=signal_divider_netlist(),
            netlist_sha256="a" * 64,
        ),
        DesignLintPolicy(signal_divider_map=mapping.model_copy(update={"dividers": (divider,)})),
    )
    entry = report.signal_divider_coverage.entries[0]
    assert entry.status == "OUT_OF_RANGE" and entry.calculated_lower_clamp_current_a is not None
    assert any("Negative-clamp injection" in issue for issue in entry.issues) == violates
    with pytest.raises(ValidationError, match="lower clamp result must match"):
        type(entry).model_validate({**entry.model_dump(), "calculated_lower_clamp_current_a": 0})


def test_lower_clamp_requires_source_and_tolerances() -> None:
    divider = signal_divider_map().dividers[0]
    with pytest.raises(ValidationError, match="source resistance and both tolerances"):
        type(divider).model_validate(
            {
                **divider.model_dump(),
                "lower_clamp": {
                    "clamp_below_reference_v": 0.3,
                    "maximum_injection_a": 0.001,
                    "basis": "Synthetic",
                },
            }
        )
