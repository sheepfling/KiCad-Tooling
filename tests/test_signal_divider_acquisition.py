"""Optional reviewed single pole acquisition budgets."""

import pytest
from pydantic import ValidationError

from kicad_tooling.hwrepo.design_lint import evaluate, text_report
from kicad_tooling.hwrepo.models import ContractCoachReport, DesignLintPolicy
from kicad_tooling.hwrepo.signal_divider_models import (
    SignalDividerAcquisitionBudget,
    SignalDividerRequirement,
    SignalDividerSourceResistance,
)
from tests.design_lint_fixtures.signal_divider import signal_divider_map, signal_divider_netlist

pytestmark = [pytest.mark.design_lint, pytest.mark.interface_lint]
RULE_ID = "interface.signal_divider_input_range_mismatch"


@pytest.mark.design_lint_rule(rule_id=RULE_ID)
@pytest.mark.parametrize(("available", "status"), ((3000, "COMPLETE"), (1000, "OUT_OF_RANGE")))
def test_acquisition_budget_checks_worst_case_time(available: float, status: str) -> None:
    mapping = signal_divider_map(tolerance_percents=(1, 2))
    (divider,) = mapping.dividers
    divider = divider.model_copy(
        update={
            "source_resistance": SignalDividerSourceResistance(
                minimum_ohms=0, maximum_ohms=1000, basis="Synthetic source"
            ),
            "acquisition_budget": SignalDividerAcquisitionBudget(
                maximum_sampling_capacitance_pf=10,
                maximum_switch_resistance_ohms=1000,
                required_time_constants=8,
                available_acquisition_ns=available,
                basis="Synthetic receiver timing",
            ),
        }
    )
    report = evaluate(
        "synthetic-acquisition",
        ContractCoachReport(
            status="READY_FOR_REVIEW",
            project_id="synthetic-acquisition",
            observed=signal_divider_netlist(),
            netlist_sha256="a" * 64,
        ),
        DesignLintPolicy(signal_divider_map=mapping.model_copy(update={"dividers": (divider,)})),
    )
    entry = report.signal_divider_coverage.entries[0]
    expected = ((223200 * 33660) / (223200 + 33660) + 1000) * 10 * 8 / 1000
    assert entry.calculated_acquisition_required_ns == pytest.approx(expected)
    assert entry.status == status
    assert "Synthetic receiver timing" in text_report(report)
    findings = [item for item in report.findings if item.rule_id == RULE_ID]
    assert bool(findings) == (status == "OUT_OF_RANGE")
    if findings:
        assert findings[0].evidence["acquisition_basis"] == ("Synthetic receiver timing",)


@pytest.mark.design_lint_rule(rule_id=RULE_ID)
def test_acquisition_requires_source_and_valid_parameters() -> None:
    (divider,) = signal_divider_map().dividers
    data = divider.model_dump()
    data["acquisition_budget"] = {
        "maximum_sampling_capacitance_pf": 10,
        "maximum_switch_resistance_ohms": 1000,
        "required_time_constants": 8,
        "available_acquisition_ns": 1000,
        "basis": "Synthetic",
    }
    with pytest.raises(ValidationError):
        SignalDividerRequirement.model_validate(data)
    with pytest.raises(ValidationError):
        SignalDividerAcquisitionBudget.model_validate(
            {**data["acquisition_budget"], "required_time_constants": 0}
        )
