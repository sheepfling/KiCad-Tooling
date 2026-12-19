"""Reviewed residual-voltage targets constrain divider acquisition screening."""

from fractions import Fraction
from math import log

import pytest
from pydantic import ValidationError

from kicad_tooling.hwrepo.design_lint import evaluate
from kicad_tooling.hwrepo.models import ContractCoachReport, DesignLintPolicy
from kicad_tooling.hwrepo.signal_divider_acquisition import divider_required_acquisition_ns
from kicad_tooling.hwrepo.signal_divider_acquisition_replay import retained_acquisition_ns
from kicad_tooling.hwrepo.signal_divider_models import (
    SignalDividerAcquisitionBudget,
    SignalDividerSourceResistance,
)
from tests.design_lint_fixtures.signal_divider import signal_divider_map, signal_divider_netlist

pytestmark = [
    pytest.mark.design_lint,
    pytest.mark.interface_lint,
    pytest.mark.design_lint_rule(rule_id="interface.signal_divider_input_range_mismatch"),
]


def budget() -> SignalDividerAcquisitionBudget:
    return SignalDividerAcquisitionBudget(
        maximum_sampling_capacitance_pf=10,
        maximum_switch_resistance_ohms=1000,
        required_time_constants=1,
        available_acquisition_ns=3000,
        maximum_input_step_v=3.3,
        maximum_residual_error_v=0.0004,
        basis="Synthetic ADC step and residual limits",
    )


def test_residual_target_uses_stricter_than_authored_time_constants() -> None:
    required = divider_required_acquisition_ns(Fraction(10000), budget())
    assert float(required) == pytest.approx(110 * log(3.3 / 0.0004))
    stricter = budget().model_copy(update={"required_time_constants": 20})
    assert divider_required_acquisition_ns(Fraction(10000), stricter) == 2200


def test_residual_target_requires_paired_positive_values() -> None:
    for changes in (
        {"maximum_input_step_v": None},
        {"maximum_residual_error_v": None},
        {"maximum_residual_error_v": 0},
    ):
        with pytest.raises(ValidationError):
            SignalDividerAcquisitionBudget.model_validate({**budget().model_dump(), **changes})


def test_saved_complete_acquisition_requires_a_satisfied_budget() -> None:
    mapping = signal_divider_map(tolerance_percents=(1, 2))
    (divider,) = mapping.dividers
    divider = divider.model_copy(
        update={
            "source_resistance": SignalDividerSourceResistance(
                minimum_ohms=0, maximum_ohms=1000, basis="Synthetic source"
            ),
            "acquisition_budget": budget(),
        }
    )
    report = evaluate(
        "synthetic-residual",
        ContractCoachReport(
            status="READY_FOR_REVIEW",
            project_id="synthetic-residual",
            observed=signal_divider_netlist(),
            netlist_sha256="a" * 64,
        ),
        DesignLintPolicy(signal_divider_map=mapping.model_copy(update={"dividers": (divider,)})),
    )
    entry = report.signal_divider_coverage.entries[0]
    assert entry.status == "COMPLETE"
    for value in (None, 3001):
        with pytest.raises(ValidationError, match="authored time budget"):
            type(entry).model_validate(
                {**entry.model_dump(), "calculated_acquisition_required_ns": value}
            )
    with pytest.raises(ValidationError, match="match retained resistance"):
        type(entry).model_validate({**entry.model_dump(), "calculated_acquisition_required_ns": 1})
    with pytest.raises(ValidationError, match="match retained resistance"):
        type(entry).model_validate({**entry.model_dump(), "acquisition_resistor_order": None})
    assert retained_acquisition_ns(entry) is not None


def test_acquisition_replay_retains_native_decimal_resistance() -> None:
    observed = signal_divider_netlist()
    observed = observed.model_copy(
        update={
            "components": {
                **observed.components,
                "R1": observed.components["R1"].model_copy(
                    update={"value": "220000.1234567890123456789"}
                ),
            }
        }
    )
    mapping = signal_divider_map(tolerance_percents=(1, 2))
    (divider,) = mapping.dividers
    divider = divider.model_copy(
        update={
            "source_resistance": SignalDividerSourceResistance(
                minimum_ohms=0, maximum_ohms=1000, basis="Synthetic source"
            ),
            "acquisition_budget": budget(),
        }
    )
    report = evaluate(
        "synthetic-precision",
        ContractCoachReport(
            status="READY_FOR_REVIEW",
            project_id="synthetic-precision",
            observed=observed,
            netlist_sha256="a" * 64,
        ),
        DesignLintPolicy(signal_divider_map=mapping.model_copy(update={"dividers": (divider,)})),
    )
    entry = report.signal_divider_coverage.entries[0]
    assert entry.nominal_resistance_decimal_ohms["R1"] == "220000.1234567890123456789"
    assert type(entry).model_validate_json(entry.model_dump_json()) == entry
    with pytest.raises(ValidationError, match="match retained resistance"):
        type(entry).model_validate({**entry.model_dump(), "nominal_resistance_decimal_ohms": {}})


def test_saved_complete_acquisition_cannot_hide_rounding_over_limit() -> None:
    mapping = signal_divider_map(tolerance_percents=(1, 2))
    (divider,) = mapping.dividers
    divider = divider.model_copy(
        update={
            "source_resistance": SignalDividerSourceResistance(
                minimum_ohms=0, maximum_ohms=1000, basis="Synthetic source"
            ),
            "acquisition_budget": budget(),
        }
    )
    report = evaluate(
        "synthetic-boundary",
        ContractCoachReport(
            status="READY_FOR_REVIEW",
            project_id="synthetic-boundary",
            observed=signal_divider_netlist(),
            netlist_sha256="a" * 64,
        ),
        DesignLintPolicy(signal_divider_map=mapping.model_copy(update={"dividers": (divider,)})),
    )
    entry = report.signal_divider_coverage.entries[0]
    required = retained_acquisition_ns(entry)
    assert required is not None
    from math import inf, nextafter

    below = nextafter(float(required), -inf)
    with pytest.raises(ValidationError):
        type(entry).model_validate(
            {
                **entry.model_dump(),
                "acquisition_budget": {
                    **entry.acquisition_budget.model_dump(),
                    "available_acquisition_ns": below,
                },
            }
        )


@pytest.mark.parametrize(("available", "expected"), ((3000, "COMPLETE"), (1000, "OUT_OF_RANGE")))
def test_residual_target_reaches_lint_evidence(available: int, expected: str) -> None:
    mapping = signal_divider_map(tolerance_percents=(1, 2))
    (divider,) = mapping.dividers
    divider = divider.model_copy(
        update={
            "source_resistance": SignalDividerSourceResistance(
                minimum_ohms=0, maximum_ohms=1000, basis="Synthetic source"
            ),
            "acquisition_budget": budget().model_copy(
                update={"available_acquisition_ns": available}
            ),
        }
    )
    report = evaluate(
        "synthetic-residual",
        ContractCoachReport(
            status="READY_FOR_REVIEW",
            project_id="synthetic-residual",
            observed=signal_divider_netlist(),
            netlist_sha256="a" * 64,
        ),
        DesignLintPolicy(signal_divider_map=mapping.model_copy(update={"dividers": (divider,)})),
    )
    assert report.signal_divider_coverage.entries[0].status == expected
    findings = [
        item
        for item in report.findings
        if item.rule_id == "interface.signal_divider_input_range_mismatch"
    ]
    if expected == "OUT_OF_RANGE":
        assert findings[0].evidence["acquisition_residual_target"] == (
            "step=3.3 V; residual=0.0004 V",
        )
    else:
        assert not findings
