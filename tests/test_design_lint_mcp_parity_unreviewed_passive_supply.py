"""CLI/MCP parity for passive named connector supply pinout review."""

from __future__ import annotations

from pathlib import Path

import pytest

from kicad_tooling.hwrepo.design_lint_finding_models import DesignLintRuleOverride
from kicad_tooling.hwrepo.design_lint_policy_models import DesignLintPolicy
from kicad_tooling.hwrepo.design_lint_report_models import DesignLintReport
from kicad_tooling.hwrepo.evidence import digest
from tests.connector_unreviewed_power_parity_support import (
    inspect_design_lint_mcp,
    install_connector_inventory_review,
)
from tests.design_lint_fixtures import generic_connector_passive_supply_netlist
from tests.electrical_parity_support import contract_netlist_xml
from tests.mcp_parity_support import parity_design_lint_policy, semantic_design_lint_report
from tests.synthetic_design_lint_project import (
    install_synthetic_netlist,
    run_design_lint_cli,
    synthetic_design_lint_project,
)

pytestmark = [
    pytest.mark.design_lint,
    pytest.mark.connector_lint,
    pytest.mark.power_lint,
    pytest.mark.evidence_lint,
    pytest.mark.parity_lint,
    pytest.mark.slow,
]

RULE_ID = "connector.unreviewed_passive_supply_assignment"
IMPLEMENTATION_OWNER = (
    "kicad_tooling/hwrepo/design_lint_connectors_unreviewed_passive_supply.py#"
    "unreviewed_passive_supply_candidates"
)


@pytest.mark.design_lint_rule(rule_id=RULE_ID)
def test_unreviewed_passive_supply_prompt_matches_between_cli_and_mcp(
    tmp_path: Path,
) -> None:
    root, native = synthetic_design_lint_project(
        tmp_path, parity_design_lint_policy(DesignLintPolicy())
    )
    install_connector_inventory_review(root)
    observed = generic_connector_passive_supply_netlist()
    install_synthetic_netlist(native, contract_netlist_xml(observed))

    process = run_design_lint_cli(tmp_path, root, native)
    assert process.returncode in {0, 1}, process.stderr + process.stdout
    cli = DesignLintReport.model_validate_json(process.stdout)
    mcp = inspect_design_lint_mcp(root, native)

    assert semantic_design_lint_report(cli) == semantic_design_lint_report(mcp)
    assert cli.status == "REVIEW"
    findings = tuple(item for item in cli.findings if item.rule_id == RULE_ID)
    assert [item.subject for item in findings] == [
        "J1.1: assigned passive supply contact is not in connector review",
        "J2.1: assigned passive supply contact is not in connector review",
    ]
    assert all(item.evidence["recognized_supply_category"] == ("vbus",) for item in findings)
    assert all(
        item.evidence["native_netlist_sha256"] == (digest(native.parent / "netlist.xml"),)
        for item in findings
    )
    rule = next(item for item in cli.rule_catalog.rules if item.rule_id == RULE_ID)
    assert rule.implementation_owner == IMPLEMENTATION_OWNER


@pytest.mark.design_lint_rule(rule_id=RULE_ID)
def test_project_can_turn_off_passive_supply_prompt_without_losing_coverage_gap(
    tmp_path: Path,
) -> None:
    policy = parity_design_lint_policy(
        DesignLintPolicy(
            rules=(
                DesignLintRuleOverride(
                    rule_id=RULE_ID,
                    mode="off",
                    reason="Synthetic owner disables this passive-contact review prompt",
                ),
            )
        )
    )
    root, native = synthetic_design_lint_project(tmp_path, policy)
    install_connector_inventory_review(root)
    install_synthetic_netlist(
        native,
        contract_netlist_xml(generic_connector_passive_supply_netlist()),
    )

    process = run_design_lint_cli(tmp_path, root, native)
    assert process.returncode in {0, 1}, process.stderr + process.stdout
    report = DesignLintReport.model_validate_json(process.stdout)
    findings = tuple(item for item in report.findings if item.rule_id == RULE_ID)

    assert report.status == "REVIEW"
    assert len(findings) == 2
    assert all(item.mode == "off" and item.disposition == "RULE_OFF" for item in findings)
    assert report.connector_coverage is not None
    assert report.connector_coverage.status == "UNDECLARED"
