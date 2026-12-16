"""Synthetic DC voltage limits for reviewed terminated RC filters."""

from decimal import Decimal
from fractions import Fraction

import pytest
from pydantic import ValidationError

from kicad_tooling.hwrepo.design_lint import evaluate
from kicad_tooling.hwrepo.design_lint_text_report import text_report
from kicad_tooling.hwrepo.models import ContractCoachReport, DesignLintPolicy
from kicad_tooling.hwrepo.rc_capacitor_voltage import (
    RcCapacitorVoltageLimit,
    rc_capacitor_dc_voltage_maximum,
)
from kicad_tooling.hwrepo.rc_filter_models import RcFilterTerminations
from kicad_tooling.hwrepo.rc_filters import scan_rc_filter_map
from tests.test_rc_filters import rc_filter_map, rc_filter_netlist

pytestmark = [
    pytest.mark.design_lint,
    pytest.mark.component_lint,
    pytest.mark.power_lint,
    pytest.mark.design_lint_rule(rule_id="filter.rc_corner_mismatch"),
]


def _terminations() -> RcFilterTerminations:
    return RcFilterTerminations(
        source_minimum_ohms=100,
        source_maximum_ohms=200,
        load_minimum_ohms=1000,
        load_maximum_ohms=2000,
        basis="Synthetic resistive loads",
    )


def _mapping(allowance: float):
    mapping = rc_filter_map()
    (item,) = mapping.filters
    item = item.model_copy(
        update={
            "resistor_tolerance_percent": 10,
            "capacitor_tolerance_percent": 1,
            "tolerance_basis": "Synthetic tolerances",
            "maximum_target_corner_hz": 10000,
            "terminations": _terminations(),
            "capacitor_voltage_limit": RcCapacitorVoltageLimit(
                maximum_input_voltage_v=12,
                allowable_v=allowance,
                maximum_utilization_fraction=0.8,
                basis="Synthetic voltage derating",
            ),
        }
    )
    return mapping.model_copy(update={"filters": (item,)})


def test_voltage_uses_minimum_series_and_maximum_load() -> None:
    assert rc_capacitor_dc_voltage_maximum(12, Decimal(1000), 10, _terminations()) == Fraction(8)


@pytest.mark.parametrize(("allowance", "status"), ((12, "COMPLETE"), (9, "OUT_OF_RANGE")))
def test_voltage_limit_is_source_bound(allowance: float, status: str) -> None:
    mapping = _mapping(allowance)
    observed = rc_filter_netlist()
    (entry,) = scan_rc_filter_map(mapping, observed, "a" * 64).entries
    assert entry.status == status
    assert entry.calculated_capacitor_dc_voltage_maximum_v == 8
    report = evaluate(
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
        finding = next(f for f in report.findings if f.rule_id == "filter.rc_corner_mismatch")
        assert finding.evidence["capacitor_voltage_basis"] == ("Synthetic voltage derating",)
        assert "Capacitor DC voltage maximum:" in text_report(report)
        assert "Synthetic voltage derating" in text_report(report)
        assert finding.evidence["calculated_capacitor_dc_voltage_maximum_v"] == ("8",)


def test_voltage_limit_requires_reviewed_bounds() -> None:
    item = _mapping(12).filters[0]
    with pytest.raises(ValidationError, match="requires terminations and resistor tolerance"):
        type(item).model_validate({**item.model_dump(), "terminations": None})


@pytest.mark.parametrize("gate", ("verify", "check_all"))
def test_voltage_limit_reaches_project_gates(tmp_path, gate: str) -> None:
    from kicad_tooling.hwrepo.contracts import read_model, write_model
    from kicad_tooling.hwrepo.project_models import ProjectTestContract
    from tests.verify_component_peer_gate_support import (
        create_component_peer_lint_project,
        run_component_peer_lint_gate,
    )

    project = create_component_peer_lint_project(tmp_path / "repository")
    path = project / "examples/projects/controller/tests/contract.json"
    contract = read_model(path, ProjectTestContract)
    policy = (contract.design_lint or DesignLintPolicy()).model_copy(
        update={"rc_filter_map": _mapping(9)}
    )
    write_model(path, contract.model_copy(update={"design_lint": policy}))
    result = run_component_peer_lint_gate(
        project,
        rule_id="filter.rc_corner_mismatch",
        gate=gate,
        observed=rc_filter_netlist(),
        output_name=f"voltage-{gate}",
        require_peer_pin_coverage=False,
        preserve_contract_metadata=True,
    )
    finding = next(f for f in result.findings if f.rule_id == "filter.rc_corner_mismatch")
    assert finding.evidence["capacitor_voltage_basis"] == ("Synthetic voltage derating",)
    assert result.rc_filter_coverage.netlist_sha256 == result.netlist_sha256
