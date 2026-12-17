"""Opt-in resistive bridges flow through project gates."""

from pathlib import Path

import pytest

from kicad_tooling.hwrepo.contracts import read_model, write_model
from kicad_tooling.hwrepo.models import DesignLintPolicy, ProjectTestContract
from kicad_tooling.hwrepo.power_path_models import power_path_map_sha256
from tests.test_power_path_resistive_chains import chain_map, chain_netlist
from tests.verify_component_peer_gate_support import (
    ProjectGate,
    create_component_peer_lint_project,
    run_component_peer_lint_gate,
)

RULE_ID = "power.mapped_series_path_mismatch"
pytestmark = [
    pytest.mark.template_checkout,
    pytest.mark.design_lint,
    pytest.mark.power_lint,
    pytest.mark.evidence_lint,
    pytest.mark.design_lint_rule(rule_id=RULE_ID),
]


@pytest.mark.parametrize("gate", ("verify", "check_all"))
@pytest.mark.parametrize("value, bypass", (("1", False), ("0R5", True), ("unknown", True)))
def test_resistive_chain_reaches_project_gates(
    tmp_path: Path, gate: ProjectGate, value: str, bypass: bool
):
    project = create_component_peer_lint_project(tmp_path / "repository")
    path_map = chain_map()
    contract_path = project / "examples/projects/controller/tests/contract.json"
    contract = read_model(contract_path, ProjectTestContract)
    policy = contract.design_lint or DesignLintPolicy()
    write_model(
        contract_path,
        contract.model_copy(
            update={"design_lint": policy.model_copy(update={"power_path_map": path_map})}
        ),
    )
    report = run_component_peer_lint_gate(
        project,
        rule_id=RULE_ID,
        gate=gate,
        observed=chain_netlist(second_value=value),
        output_name=f"chain-{gate}-{value}",
        require_peer_pin_coverage=False,
        preserve_contract_metadata=True,
    )
    run = next(item for item in report.mapped_check_runs if item.rule_id == RULE_ID)
    assert run.map_sha256 == power_path_map_sha256(path_map)
    findings = tuple(item for item in report.findings if item.rule_id == RULE_ID)
    assert len(findings) == int(bypass)
    if bypass and value == "unknown":
        assert any("unknown resistance" in issue for issue in findings[0].evidence["issues"])
    elif bypass:
        assert any(
            "R9 → R10 is a 1 ohm resistor chain" in issue
            for issue in findings[0].evidence["issues"]
        )
