"""Inclusive decimal boundaries for mapped signal dividers."""

from __future__ import annotations

import math

import pytest

from kicad_tooling.hwrepo.design_lint import evaluate
from kicad_tooling.hwrepo.models import ComponentContract, ContractCoachReport, DesignLintPolicy
from tests.design_lint_fixtures.signal_divider import signal_divider_map, signal_divider_netlist

pytestmark = [pytest.mark.design_lint, pytest.mark.interface_lint]
RULE_ID = "interface.signal_divider_input_range_mismatch"


@pytest.mark.design_lint_rule(rule_id=RULE_ID)
@pytest.mark.parametrize(
    ("minimum", "maximum", "expected"),
    (
        (3.75, 6.25, "COMPLETE"),
        (math.nextafter(3.75, math.inf), 6.25, "OUT_OF_RANGE"),
        (3.75, math.nextafter(6.25, -math.inf), "OUT_OF_RANGE"),
    ),
)
def test_tolerance_limits_compare_exact_decimal_bounds(
    minimum: float, maximum: float, expected: str
) -> None:
    specification = signal_divider_map(tolerance_percents=(25.0, 25.0))
    (divider,) = specification.dividers
    divider = divider.model_copy(
        update={
            "upper_resistor": divider.upper_resistor.model_copy(
                update={
                    "minimum_nominal_resistance_ohms": 1000,
                    "maximum_nominal_resistance_ohms": 1000,
                }
            ),
            "lower_resistor": divider.lower_resistor.model_copy(
                update={
                    "minimum_nominal_resistance_ohms": 1000,
                    "maximum_nominal_resistance_ohms": 1000,
                }
            ),
            "minimum_source_voltage_v": 10.0,
            "maximum_source_voltage_v": 10.0,
            "minimum_input_voltage_v": minimum,
            "maximum_input_voltage_v": maximum,
        }
    )
    observed = signal_divider_netlist()
    observed = observed.model_copy(
        update={
            "components": {
                **observed.components,
                "R1": ComponentContract(value="1k", footprint="Synthetic:0603"),
                "R2": ComponentContract(value="1k", footprint="Synthetic:0603"),
            }
        }
    )
    report = evaluate(
        "synthetic-boundaries",
        ContractCoachReport(
            status="READY_FOR_REVIEW",
            project_id="synthetic-boundaries",
            observed=observed,
            netlist_sha256="a" * 64,
        ),
        DesignLintPolicy(
            signal_divider_map=specification.model_copy(update={"dividers": (divider,)})
        ),
    )
    entry = report.signal_divider_coverage.entries[0]
    assert entry.calculated_tolerance_input_minimum_v == 3.75
    assert entry.calculated_tolerance_input_maximum_v == 6.25
    assert entry.status == expected
    assert any(finding.rule_id == RULE_ID for finding in report.findings) == (
        expected == "OUT_OF_RANGE"
    )
