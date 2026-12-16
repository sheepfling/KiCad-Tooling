"""Check authored component tolerances for mapped RC filters."""

import pytest
from pydantic import ValidationError

from kicad_tooling.hwrepo.contracts import read_model, write_model
from kicad_tooling.hwrepo.design_lint import evaluate
from kicad_tooling.hwrepo.models import ContractCoachReport, DesignLintPolicy, RcFilterMap
from kicad_tooling.hwrepo.project_models import ProjectTestContract
from tests.test_rc_filters import rc_filter_map, rc_filter_netlist

pytestmark = [
    pytest.mark.design_lint,
    pytest.mark.component_lint,
    pytest.mark.design_lint_rule(rule_id="filter.rc_corner_mismatch"),
]


def test_tolerance_detects_corner_fault_with_nominal_control() -> None:
    mapping = rc_filter_map()
    (requirement,) = mapping.filters
    requirement = requirement.model_copy(
        update={
            "resistor_tolerance_percent": 5.0,
            "capacitor_tolerance_percent": 10.0,
            "tolerance_basis": "Synthetic R and C limits",
        }
    )
    coach = ContractCoachReport(
        status="READY_FOR_REVIEW",
        project_id="synthetic-rc",
        observed=rc_filter_netlist(),
        netlist_sha256="a" * 64,
    )
    result = evaluate(
        "synthetic-rc", coach, DesignLintPolicy(rc_filter_map=RcFilterMap(filters=(requirement,)))
    )
    (entry,) = result.rc_filter_coverage.entries
    assert entry.status == "OUT_OF_RANGE"
    assert entry.calculated_corner_hz is not None
    assert entry.calculated_corner_minimum_hz == pytest.approx(entry.calculated_corner_hz / 1.155)
    assert entry.calculated_corner_maximum_hz == pytest.approx(entry.calculated_corner_hz / 0.855)
    finding = next(f for f in result.findings if f.rule_id == "filter.rc_corner_mismatch")
    assert finding.evidence["tolerance_basis"] == ("Synthetic R and C limits",)


def test_tolerance_control_and_partial_configuration() -> None:
    data = rc_filter_map().filters[0].model_dump()
    with pytest.raises(ValidationError, match="tolerances and basis"):
        type(rc_filter_map().filters[0]).model_validate({**data, "resistor_tolerance_percent": 1})
    requirement = type(rc_filter_map().filters[0]).model_validate(
        {
            **data,
            "resistor_tolerance_percent": 1,
            "capacitor_tolerance_percent": 1,
            "tolerance_basis": "Synthetic limits",
            "minimum_target_corner_hz": 1500,
            "maximum_target_corner_hz": 1700,
        }
    )
    coach = ContractCoachReport(
        status="READY_FOR_REVIEW",
        project_id="synthetic-rc",
        observed=rc_filter_netlist(),
        netlist_sha256="a" * 64,
    )
    result = evaluate(
        "synthetic-rc", coach, DesignLintPolicy(rc_filter_map=RcFilterMap(filters=(requirement,)))
    )
    assert result.rc_filter_coverage.entries[0].status == "COMPLETE"


@pytest.mark.parametrize("gate", ("verify", "check_all"))
def test_tolerance_reaches_project_gates(tmp_path, gate: str) -> None:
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
            "resistor_tolerance_percent": 5.0,
            "capacitor_tolerance_percent": 10.0,
            "tolerance_basis": "Synthetic R and C limits",
        }
    )
    policy = contract.design_lint or DesignLintPolicy()
    policy = policy.model_copy(
        update={"rc_filter_map": mapping.model_copy(update={"filters": (item,)})}
    )
    write_model(path, contract.model_copy(update={"design_lint": policy}))
    result = run_component_peer_lint_gate(
        project,
        rule_id="filter.rc_corner_mismatch",
        gate=gate,
        observed=rc_filter_netlist(),
        output_name=f"rc-tolerance-{gate}",
        require_peer_pin_coverage=False,
        preserve_contract_metadata=True,
    )
    finding = next(f for f in result.findings if f.rule_id == "filter.rc_corner_mismatch")
    assert finding.evidence["tolerance_basis"] == ("Synthetic R and C limits",)
    assert result.rc_filter_coverage.netlist_sha256 == result.netlist_sha256
