"""Project gates retain the reviewed acquisition budget and source evidence."""

import pytest

from kicad_tooling.hwrepo.contracts import read_model, write_model
from kicad_tooling.hwrepo.design_lint_policy_models import DesignLintPolicy
from kicad_tooling.hwrepo.project_models import ProjectTestContract
from kicad_tooling.hwrepo.signal_divider_models import (
    SignalDividerAcquisitionBudget,
    SignalDividerSourceResistance,
)
from tests.design_lint_fixtures.signal_divider import signal_divider_map, signal_divider_netlist
from tests.verify_component_peer_gate_support import (
    create_component_peer_lint_project,
    run_component_peer_lint_gate,
)

RULE_ID = "interface.signal_divider_input_range_mismatch"
pytestmark = [
    pytest.mark.design_lint,
    pytest.mark.interface_lint,
    pytest.mark.design_lint_rule(rule_id=RULE_ID),
]


@pytest.mark.parametrize("gate", ("verify", "check_all"))
@pytest.mark.parametrize(("available", "expected"), ((3000, False), (1000, True)))
def test_acquisition_budget_reaches_project_gates(
    tmp_path, gate: str, available: float, expected: bool
) -> None:
    project = create_component_peer_lint_project(tmp_path / "repository")
    path = project / "examples/projects/controller/tests/contract.json"
    contract = read_model(path, ProjectTestContract)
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
                basis="Synthetic timing",
            ),
        }
    )
    policy = (contract.design_lint or DesignLintPolicy()).model_copy(
        update={"signal_divider_map": mapping.model_copy(update={"dividers": (divider,)})}
    )
    write_model(path, contract.model_copy(update={"design_lint": policy}))
    report = run_component_peer_lint_gate(
        project,
        rule_id=RULE_ID,
        gate=gate,
        observed=signal_divider_netlist(),
        output_name=f"acquisition-{gate}-{int(available)}",
        require_peer_pin_coverage=False,
        preserve_contract_metadata=True,
    )
    coverage = report.signal_divider_coverage
    assert coverage.netlist_sha256 == report.netlist_sha256
    assert coverage.entries[0].calculated_acquisition_required_ns is not None
    findings = [item for item in report.findings if item.rule_id == RULE_ID]
    assert bool(findings) == expected
    if findings:
        assert findings[0].evidence["acquisition_basis"] == ("Synthetic timing",)
