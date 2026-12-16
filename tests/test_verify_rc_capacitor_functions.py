"""Carry mapped RC capacitor functions through project verification."""

import pytest

from kicad_tooling.hwrepo.contracts import read_model, write_model
from kicad_tooling.hwrepo.models import DesignLintPolicy, ProjectTestContract
from tests.test_rc_filters import rc_filter_map, rc_filter_netlist
from tests.verify_component_peer_gate_support import (
    create_component_peer_lint_project,
    run_component_peer_lint_gate,
)

pytestmark = [
    pytest.mark.template_checkout,
    pytest.mark.design_lint,
    pytest.mark.component_lint,
    pytest.mark.evidence_lint,
    pytest.mark.design_lint_rule(rule_id="filter.rc_corner_mismatch"),
]


@pytest.mark.parametrize("gate", ("verify", "check_all"))
def test_capacitor_functions_reach_project_gates(tmp_path, gate) -> None:
    project = create_component_peer_lint_project(tmp_path / "repository")
    path = project / "examples/projects/controller/tests/contract.json"
    contract = read_model(path, ProjectTestContract)
    mapping = rc_filter_map()
    (item,) = mapping.filters
    item = item.model_copy(
        update={
            "expected_capacitor_signal_function": "+",
            "expected_capacitor_reference_function": "-",
            "expected_capacitor_part_id": "CAP-SYNTHETIC",
        }
    )
    policy = (contract.design_lint or DesignLintPolicy()).model_copy(
        update={"rc_filter_map": mapping.model_copy(update={"filters": (item,)})}
    )
    write_model(path, contract.model_copy(update={"design_lint": policy}))
    observed = rc_filter_netlist().model_copy(update={"pin_functions": {"C1.1": "-", "C1.2": "+"}})
    report = run_component_peer_lint_gate(
        project,
        rule_id="filter.rc_corner_mismatch",
        gate=gate,
        observed=observed,
        output_name=f"rc-functions-{gate}",
        require_peer_pin_coverage=False,
        preserve_contract_metadata=True,
    )
    finding = next(f for f in report.findings if f.rule_id == "filter.rc_corner_mismatch")
    assert finding.evidence["expected_capacitor_functions"] == ("+", "-")
    assert finding.evidence["observed_capacitor_functions"] == ("-", "+")
    assert finding.evidence["expected_capacitor_part_id"] == ("CAP-SYNTHETIC",)
    assert finding.evidence["observed_capacitor_part_id"] == ("unknown",)
    assert report.rc_filter_coverage.netlist_sha256 == report.netlist_sha256
