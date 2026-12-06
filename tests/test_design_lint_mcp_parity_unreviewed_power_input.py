"""CLI/MCP parity for missing connector power-input pinout dispositions."""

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
from tests.design_lint_fixtures.connector_unreviewed_power_input import (
    connected_power_input_connector,
)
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

RULE_ID = "connector.unreviewed_power_input_assignment"
IMPLEMENTATION_OWNER = (
    "kicad_tooling/hwrepo/design_lint_connectors_unreviewed_power_input.py#"
    "unreviewed_connected_power_input_candidates"
)


@pytest.mark.design_lint_rule(rule_id=RULE_ID)
def test_unreviewed_assigned_power_input_review_matches_between_cli_and_mcp(
    tmp_path: Path,
) -> None:
    root, native = synthetic_design_lint_project(
        tmp_path, parity_design_lint_policy(DesignLintPolicy())
    )
    install_connector_inventory_review(root)
    observed = connected_power_input_connector()
    install_synthetic_netlist(native, contract_netlist_xml(observed))

    process = run_design_lint_cli(tmp_path, root, native)
    assert process.returncode in {0, 1}, process.stderr + process.stdout
    cli = DesignLintReport.model_validate_json(process.stdout)
    mcp = inspect_design_lint_mcp(root, native)

    assert semantic_design_lint_report(cli) == semantic_design_lint_report(mcp)
    assert cli.status == "REVIEW"
    assert cli.connector_coverage is not None
    assert cli.connector_coverage.inventory_review_basis == (
        "Synthetic review checked the complete connector inventory"
    )
    findings = tuple(item for item in cli.findings if item.rule_id == RULE_ID)
    assert len(findings) == 1
    assert findings[0].subject == (
        "J1.1: assigned native power-input contact is not in connector review"
    )
    assert findings[0].evidence["native_netlist_sha256"] == (digest(native.parent / "netlist.xml"),)
    rule = next(item for item in cli.rule_catalog.rules if item.rule_id == RULE_ID)
    assert rule.implementation_owner == IMPLEMENTATION_OWNER


@pytest.mark.design_lint_rule(rule_id=RULE_ID)
def test_project_can_turn_off_unreviewed_power_input_prompt_without_losing_coverage_gap(
    tmp_path: Path,
) -> None:
    policy = parity_design_lint_policy(
        DesignLintPolicy(
            rules=(
                DesignLintRuleOverride(
                    rule_id=RULE_ID,
                    mode="off",
                    reason="Synthetic owner has reviewed this scope outside the tooling contract",
                ),
            )
        )
    )
    root, native = synthetic_design_lint_project(tmp_path, policy)
    install_connector_inventory_review(root)
    install_synthetic_netlist(native, contract_netlist_xml(connected_power_input_connector()))

    process = run_design_lint_cli(tmp_path, root, native)
    assert process.returncode in {0, 1}, process.stderr + process.stdout
    report = DesignLintReport.model_validate_json(process.stdout)
    finding = next(item for item in report.findings if item.rule_id == RULE_ID)

    assert finding.mode == "off"
    assert finding.disposition == "RULE_OFF"
    assert report.status == "REVIEW"
    assert report.connector_coverage is not None
    assert report.connector_coverage.status == "UNDECLARED"
