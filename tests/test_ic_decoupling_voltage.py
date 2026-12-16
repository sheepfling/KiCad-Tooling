"""Reviewed voltage utilization for exact mapped decoupling capacitors."""

import pytest
from pydantic import ValidationError

from kicad_tooling.hwrepo.design_lint import evaluate
from kicad_tooling.hwrepo.design_lint_ic_decoupling_candidate_evidence import (
    ic_decoupling_total_pf,
    review_ic_decoupling_requirement,
)
from kicad_tooling.hwrepo.ic_capacitor_voltage_envelope import IcCapacitorVoltageEnvelope
from kicad_tooling.hwrepo.ic_decoupling_models import IcDecouplingCapacitorRequirement
from kicad_tooling.hwrepo.models import DesignLintPolicy
from tests.design_lint_fixtures import coach
from tests.design_lint_fixtures.ic_decoupling import ic_decoupling_map, ic_decoupling_netlist

pytestmark = [pytest.mark.design_lint, pytest.mark.power_lint]
RULE = "power.ic_decoupling_below_project_minimum"


def voltage_envelope(stress: float) -> IcCapacitorVoltageEnvelope:
    return IcCapacitorVoltageEnvelope(
        rated_working_voltage_v=10,
        maximum_expected_voltage_v=stress,
        maximum_utilization_fraction=0.5,
        rating_basis="Synthetic working rating",
        stress_basis="Synthetic maximum differential voltage",
    )


@pytest.mark.design_lint_rule(rule_id=RULE)
@pytest.mark.parametrize("stress, fault", ((4.9, False), (5.0, False), (5.01, True)))
def test_mapped_capacitor_voltage_boundary(stress: float, fault: bool) -> None:
    mapping = ic_decoupling_map()
    (requirement,) = mapping.requirements
    cap = requirement.capacitors[0].model_copy(
        update={"expected_part_id": "CAP-123", "voltage_envelope": voltage_envelope(stress)}
    )
    requirement = requirement.model_copy(update={"capacitors": (cap,)})
    mapping = mapping.model_copy(update={"requirements": (requirement,)})
    observed = ic_decoupling_netlist(("100nF",))
    component = observed.components["C1"].model_copy(update={"part_id": "CAP-123"})
    observed = observed.model_copy(update={"components": {**observed.components, "C1": component}})
    review = review_ic_decoupling_requirement(observed, requirement)
    report = evaluate(
        "synthetic-voltage", coach(observed), DesignLintPolicy(ic_decoupling_map=mapping)
    )
    findings = [item for item in report.findings if item.rule_id == RULE]
    assert len(findings) == int(fault)
    assert ic_decoupling_total_pf(review) == (None if fault else 100_000)
    if fault:
        assert findings[0].mode == "review"
        assert "voltage_envelope_C1" in findings[0].evidence
        assert any("voltage utilization" in issue for issue in review.issues)


def test_voltage_envelope_requires_exact_part_identity() -> None:
    with pytest.raises(ValidationError, match="exact capacitor part ID"):
        IcDecouplingCapacitorRequirement(
            reference="C1",
            expected_symbol="Device:C",
            expected_footprint="Synthetic:0603",
            power_pin="C1.1",
            return_pin="C1.2",
            voltage_envelope=voltage_envelope(5),
        )


@pytest.mark.parametrize("stress", (-1, float("inf"), float("nan")))
def test_voltage_envelope_rejects_invalid_stress(stress: float) -> None:
    with pytest.raises(ValidationError):
        voltage_envelope(stress)
