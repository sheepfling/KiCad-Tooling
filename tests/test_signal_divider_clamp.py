"""Positive DC clamp injection uses reviewed source and resistor bounds."""

from fractions import Fraction

import pytest
from pydantic import ValidationError

from kicad_tooling.hwrepo.design_lint import evaluate
from kicad_tooling.hwrepo.models import ContractCoachReport, DesignLintPolicy
from kicad_tooling.hwrepo.signal_divider_clamp import (
    SignalDividerUpperClamp,
    divider_upper_clamp_current,
)
from kicad_tooling.hwrepo.signal_divider_models import SignalDividerSourceResistance
from tests.design_lint_fixtures.signal_divider import signal_divider_map, signal_divider_netlist

pytestmark = [
    pytest.mark.design_lint,
    pytest.mark.interface_lint,
    pytest.mark.design_lint_rule(rule_id="interface.signal_divider_input_range_mismatch"),
]


def test_clamp_current_uses_worst_resistance_and_signed_receiver_current() -> None:
    current = divider_upper_clamp_current(24, 220000, 33000, 1, 2, 0, 1000, -1e-6, 2.5)
    assert current == Fraction("21.5") / 217800 - Fraction("2.5") / 33660 + Fraction("0.000001")
    assert divider_upper_clamp_current(2, 220000, 33000, 1, 2, 0, 1000, 0, 3.6) == 0


@pytest.mark.parametrize(("limit", "status"), ((0.001, "COMPLETE"), (0.00001, "OUT_OF_RANGE")))
def test_clamp_limit_reaches_lint_evidence(limit: float, status: str) -> None:
    mapping = signal_divider_map(tolerance_percents=(1, 2))
    (divider,) = mapping.dividers
    clamp = SignalDividerUpperClamp(
        minimum_clamp_v=2.5, maximum_injection_a=limit, basis="Synthetic DC clamp rating"
    )
    divider = divider.model_copy(
        update={
            "source_resistance": SignalDividerSourceResistance(
                minimum_ohms=0, maximum_ohms=1000, basis="Synthetic source"
            ),
            "upper_clamp": clamp,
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
    assert entry.status == status
    assert entry.calculated_upper_clamp_current_a is not None
    findings = [
        item
        for item in report.findings
        if item.rule_id == "interface.signal_divider_input_range_mismatch"
    ]
    if status == "OUT_OF_RANGE":
        assert findings[0].evidence["upper_clamp_basis"] == ("Synthetic DC clamp rating",)
    with pytest.raises(ValidationError, match="retained resistance and source evidence"):
        type(entry).model_validate(
            {**entry.model_dump(), "status": "COMPLETE", "calculated_upper_clamp_current_a": 1}
        )

    with pytest.raises(ValidationError, match="retained resistance and source evidence"):
        type(entry).model_validate(
            {**entry.model_dump(), "nominal_resistance_decimal_ohms": {"R1": "1", "R2": "33000"}}
        )


def test_clamp_requires_source_and_tolerances() -> None:
    (divider,) = signal_divider_map().dividers
    with pytest.raises(ValidationError, match="source resistance and both tolerances"):
        type(divider).model_validate(
            {
                **divider.model_dump(),
                "upper_clamp": {
                    "minimum_clamp_v": 3.6,
                    "maximum_injection_a": 0.001,
                    "basis": "Synthetic clamp",
                },
            }
        )
