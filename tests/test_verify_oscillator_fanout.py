"""Verify authored oscillator fanout policy through project gates."""

from pathlib import Path

import pytest

from kicad_tooling.hwrepo.contracts import read_model, write_model
from kicad_tooling.hwrepo.models import (
    ComponentContract,
    DesignLintIgnore,
    DesignLintPolicy,
    ProjectTestContract,
)
from tests.test_oscillator_output_paths import oscillator_output_netlist, oscillator_output_path_map
from tests.verify_component_peer_gate_support import (
    create_component_peer_lint_project,
    run_component_peer_lint_gate,
    set_component_peer_rule_policy,
)

RULE = "oscillator.output_load_path_mismatch"
pytestmark = [
    pytest.mark.template_checkout,
    pytest.mark.design_lint,
    pytest.mark.component_lint,
    pytest.mark.evidence_lint,
    pytest.mark.design_lint_rule(rule_id=RULE),
    pytest.mark.rule_gate_integrity,
]


@pytest.mark.parametrize("gate", ("verify", "check_all"))
@pytest.mark.parametrize("decision", ("review", "block", "off", "ignore", "allowed"))
def test_fanout_policy_reaches_project_gates(tmp_path: Path, gate: str, decision: str) -> None:
    project = create_component_peer_lint_project(tmp_path / "repository")
    path = project / "examples/projects/controller/tests/contract.json"
    contract = read_model(path, ProjectTestContract)
    mapping = oscillator_output_path_map()
    (requirement,) = mapping.paths
    requirement = requirement.model_copy(
        update={
            "review_unlisted_net_pins": True,
            "additional_net_pins": ("U4.1",) if decision == "allowed" else (),
        }
    )
    policy = (contract.design_lint or DesignLintPolicy()).model_copy(
        update={"oscillator_output_path_map": mapping.model_copy(update={"paths": (requirement,)})}
    )
    write_model(path, contract.model_copy(update={"design_lint": policy}))
    observed = oscillator_output_netlist()
    observed = observed.model_copy(
        update={
            "nets": {**observed.nets, "CLK_LOAD": (*observed.nets["CLK_LOAD"], "U4.1")},
            "components": {
                **observed.components,
                "U4": ComponentContract(value="Synthetic load", footprint="Synthetic:SOIC8"),
            },
            "component_symbols": {**observed.component_symbols, "U4": "Synthetic:ReceiverC"},
            "component_pin_numbers": {**observed.component_pin_numbers, "U4": ("1",)},
        }
    )

    def run(name: str):
        return run_component_peer_lint_gate(
            project,
            rule_id=RULE,
            gate=gate,
            observed=observed,
            output_name=name,
            require_peer_pin_coverage=False,
            preserve_contract_metadata=True,
        )

    if decision == "ignore":
        baseline = next(f for f in run("baseline").findings if f.rule_id == RULE)
        set_component_peer_rule_policy(
            project,
            rule_id=RULE,
            mode=None,
            ignores=(
                DesignLintIgnore(
                    rule_id=RULE,
                    fingerprint=baseline.fingerprint,
                    reason="Synthetic reviewed fanout exception",
                ),
            ),
            reason="Synthetic fanout policy",
        )
    elif decision != "allowed":
        set_component_peer_rule_policy(
            project, rule_id=RULE, mode=decision, reason="Synthetic fanout policy"
        )
    report = run(f"fanout-{decision}-{gate}")
    coverage = next(item for item in report.mapped_check_runs if item.rule_id == RULE)
    assert coverage.netlist_sha256 == report.netlist_sha256
    findings = tuple(f for f in report.findings if f.rule_id == RULE)
    if decision == "allowed":
        assert not findings
        assert coverage.finding_count == 0
    else:
        (finding,) = findings
        assert finding.evidence["issues"] == ("unlisted fitted path pin U4.1 on CLK_LOAD",)
        assert finding.mode == ("review" if decision == "ignore" else decision)
        assert finding.disposition == {"off": "RULE_OFF", "ignore": "IGNORED"}.get(decision, "OPEN")
