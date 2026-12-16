"""Reviewed DC dissipation for a terminated RC filter."""

from decimal import Decimal
from fractions import Fraction

import pytest
from pydantic import ValidationError

from kicad_tooling.hwrepo.design_lint import evaluate
from kicad_tooling.hwrepo.design_lint_text_report import text_report
from kicad_tooling.hwrepo.models import ContractCoachReport, DesignLintPolicy
from kicad_tooling.hwrepo.rc_filter_models import RcFilterTerminations
from kicad_tooling.hwrepo.rc_filters import scan_rc_filter_map
from kicad_tooling.hwrepo.rc_resistor_power import (
    RcResistorPowerLimit,
    rc_resistor_dc_power_maximum,
)
from tests.test_rc_filters import rc_filter_map, rc_filter_netlist

pytestmark = [
    pytest.mark.design_lint,
    pytest.mark.component_lint,
    pytest.mark.power_lint,
    pytest.mark.design_lint_rule(rule_id="filter.rc_corner_mismatch"),
]


@pytest.mark.parametrize(
    ("load", "expected"), ((1000, "0.001"), (800, "0.00125"), (1200, "1/1200"))
)
def test_power_maximum_includes_interior_resistance(load: int, expected: str) -> None:
    # V=2, R=1000±50%, with the peak at R=Rs+RL.
    assert rc_resistor_dc_power_maximum(2, Decimal(1000), 50, 0, load) == Fraction(expected)


@pytest.mark.parametrize(("allowance", "status"), ((0.01, "COMPLETE"), (0.0001, "OUT_OF_RANGE")))
def test_rc_power_limit_is_source_bound(allowance: float, status: str) -> None:
    mapping = rc_filter_map()
    (item,) = mapping.filters
    item = item.model_copy(
        update={
            "resistor_tolerance_percent": 1,
            "capacitor_tolerance_percent": 1,
            "tolerance_basis": "Synthetic tolerance",
            "maximum_target_corner_hz": 4000,
            "terminations": RcFilterTerminations(
                source_minimum_ohms=0,
                source_maximum_ohms=0,
                load_minimum_ohms=1000,
                load_maximum_ohms=1000,
                basis="Synthetic load",
            ),
            "power_limit": RcResistorPowerLimit(
                maximum_input_voltage_v=2,
                allowable_w=allowance,
                maximum_utilization_fraction=0.8,
                basis="Synthetic derating",
            ),
        }
    )
    mapping = mapping.model_copy(update={"filters": (item,)})
    observed = rc_filter_netlist()
    (entry,) = scan_rc_filter_map(mapping, observed, "a" * 64).entries
    assert entry.status == status
    assert entry.calculated_resistor_power_maximum_w == pytest.approx(0.001)
    result = evaluate(
        "synthetic",
        ContractCoachReport(
            status="READY_FOR_REVIEW",
            project_id="synthetic",
            observed=observed,
            netlist_sha256="a" * 64,
        ),
        DesignLintPolicy(rc_filter_map=mapping),
    )
    if status == "OUT_OF_RANGE":
        finding = next(f for f in result.findings if f.rule_id == "filter.rc_corner_mismatch")
        assert finding.evidence["resistor_power_basis"] == ("Synthetic derating",)
        assert "Resistor DC power maximum:" in text_report(result)
        assert "Synthetic derating" in text_report(result)


def test_power_requires_terminations_and_tolerance() -> None:
    item = rc_filter_map().filters[0]
    payload = item.model_dump()
    payload["power_limit"] = {
        "maximum_input_voltage_v": 2,
        "allowable_w": 1,
        "maximum_utilization_fraction": 0.8,
        "basis": "Synthetic",
    }
    with pytest.raises(ValidationError, match="requires terminations"):
        type(item).model_validate(payload)


@pytest.mark.parametrize("gate", ("verify", "check_all"))
def test_power_limit_reaches_project_gates(tmp_path, gate: str) -> None:
    from kicad_tooling.hwrepo.contracts import read_model, write_model
    from kicad_tooling.hwrepo.project_models import ProjectTestContract
    from tests.verify_component_peer_gate_support import (
        create_component_peer_lint_project,
        run_component_peer_lint_gate,
    )

    project = create_component_peer_lint_project(tmp_path / "repository")
    path = project / "examples/projects/controller/tests/contract.json"
    contract = read_model(path, ProjectTestContract)
    mapping = rc_filter_map()
    (item,) = mapping.filters
    item = item.model_copy(
        update={
            "resistor_tolerance_percent": 1,
            "capacitor_tolerance_percent": 1,
            "tolerance_basis": "Synthetic tolerance",
            "maximum_target_corner_hz": 4000,
            "terminations": RcFilterTerminations(
                source_minimum_ohms=0,
                source_maximum_ohms=0,
                load_minimum_ohms=1000,
                load_maximum_ohms=1000,
                basis="Synthetic load",
            ),
            "power_limit": RcResistorPowerLimit(
                maximum_input_voltage_v=2,
                allowable_w=0.0001,
                maximum_utilization_fraction=0.8,
                basis="Synthetic derating",
            ),
        }
    )
    policy = (contract.design_lint or DesignLintPolicy()).model_copy(
        update={"rc_filter_map": mapping.model_copy(update={"filters": (item,)})}
    )
    write_model(path, contract.model_copy(update={"design_lint": policy}))
    result = run_component_peer_lint_gate(
        project,
        rule_id="filter.rc_corner_mismatch",
        gate=gate,
        observed=rc_filter_netlist(),
        output_name=f"power-{gate}",
        require_peer_pin_coverage=False,
        preserve_contract_metadata=True,
    )
    finding = next(f for f in result.findings if f.rule_id == "filter.rc_corner_mismatch")
    assert finding.evidence["resistor_power_basis"] == ("Synthetic derating",)
    assert result.rc_filter_coverage.netlist_sha256 == result.netlist_sha256
