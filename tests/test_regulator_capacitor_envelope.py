"""Reviewed regulator capacitor effective-value and ESR windows."""

from decimal import Decimal

import pytest
from pydantic import ValidationError

from kicad_tooling.hwrepo.regulator_capacitor_envelope import (
    CapacitorWorkingVoltage,
    RegulatorCapacitorEnvelope,
    regulator_capacitor_envelope_issues,
)
from kicad_tooling.hwrepo.regulator_passive_checks import regulator_passive_topology_issues
from tests.test_regulator_feedback import regulator_netlist
from tests.test_regulator_required_passives import topology_map

pytestmark = [
    pytest.mark.design_lint,
    pytest.mark.power_lint,
    pytest.mark.design_lint_rule(rule_id="power.regulator_required_passive_topology_mismatch"),
]


def envelope() -> RegulatorCapacitorEnvelope:
    return RegulatorCapacitorEnvelope(
        minimum_retained_fraction=0.8,
        maximum_retained_fraction=1.1,
        minimum_effective_pf=80,
        maximum_effective_pf=110,
        minimum_esr_ohms=0.02,
        maximum_esr_ohms=0.1,
        allowed_minimum_esr_ohms=0.01,
        allowed_maximum_esr_ohms=0.2,
        basis="Synthetic operating conditions",
    )


def test_capacitor_envelope_boundaries_and_faults() -> None:
    limits = envelope()
    assert not regulator_capacitor_envelope_issues(limits, Decimal(100), "C1")
    bad = limits.model_copy(update={"minimum_retained_fraction": 0.5, "maximum_esr_ohms": 0.3})
    assert len(regulator_capacitor_envelope_issues(bad, Decimal(100), "C1")) == 2


def test_capacitor_envelope_checks_mapped_passive() -> None:
    mapping = topology_map()
    item = mapping.requirements[0]
    passive = item.required_passives[0].model_copy(update={"capacitor_envelope": envelope()})
    mapping = mapping.model_copy(
        update={"requirements": (item.model_copy(update={"required_passives": (passive,)}),)}
    )
    observed = regulator_netlist(with_compensation_capacitor=True)
    assert not regulator_passive_topology_issues(mapping, observed)
    faulty = passive.model_copy(
        update={"capacitor_envelope": envelope().model_copy(update={"maximum_esr_ohms": 0.3})}
    )
    mapping = mapping.model_copy(
        update={"requirements": (item.model_copy(update={"required_passives": (faulty,)}),)}
    )
    assert "ESR" in str(regulator_passive_topology_issues(mapping, observed))


def test_envelope_requires_ordered_bounds_and_capacitor_identity() -> None:
    with pytest.raises(ValidationError, match="ESR bounds"):
        RegulatorCapacitorEnvelope.model_validate(
            {
                **envelope().model_dump(),
                "minimum_esr_ohms": 1,
            }
        )
    passive = topology_map().requirements[0].required_passives[0]
    with pytest.raises(ValidationError, match="Device:C"):
        type(passive).model_validate(
            {
                **passive.model_dump(),
                "capacitor_envelope": envelope(),
                "component": {**passive.component.model_dump(), "symbol": "Device:R"},
            }
        )


@pytest.mark.parametrize(("applied", "violates"), ((8, False), (8.01, True)))
def test_capacitor_working_voltage_uses_derated_limit(applied: float, violates: bool) -> None:
    limits = envelope().model_copy(
        update={
            "working_voltage": CapacitorWorkingVoltage(
                maximum_applied_v=applied,
                allowable_v=10,
                maximum_utilization_fraction=0.8,
                basis="Synthetic voltage rating",
            ),
        }
    )
    issues = regulator_capacitor_envelope_issues(limits, Decimal(100), "C1")
    assert bool(issues) is violates
    if violates:
        assert "working voltage" in issues[0]
