"""Verify passive connector return pinout prompts match across CLI and MCP."""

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
from tests.design_lint_fixtures.connector_unreviewed_passive_return import (
    passive_return_connector_netlist,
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
    pytest.mark.return_path_lint,
    pytest.mark.evidence_lint,
    pytest.mark.parity_lint,
    pytest.mark.slow,
]

RULE_ID = "connector.unreviewed_passive_return_assignment"
IMPLEMENTATION_OWNER = (
    "kicad_tooling/hwrepo/design_lint_connectors_unreviewed_passive_return.py#"
    "unreviewed_passive_return_candidates"
)


def _project(tmp_path: Path, policy: DesignLintPolicy):
    root, native = synthetic_design_lint_project(tmp_path, parity_design_lint_policy(policy))
    install_connector_inventory_review(root)
    install_synthetic_netlist(native, contract_netlist_xml(passive_return_connector_netlist()))
    return root, native


@pytest.mark.design_lint_rule(rule_id=RULE_ID)
def test_unreviewed_passive_return_prompt_matches_between_cli_and_mcp(
    tmp_path: Path,
) -> None:
    root, native = _project(tmp_path, DesignLintPolicy())

    process = run_design_lint_cli(tmp_path, root, native)
    assert process.returncode in {0, 1}, process.stderr + process.stdout
    cli = DesignLintReport.model_validate_json(process.stdout)
    mcp = inspect_design_lint_mcp(root, native)

    assert semantic_design_lint_report(cli) == semantic_design_lint_report(mcp)
    assert cli.status == "REVIEW"
    findings = tuple(item for item in cli.findings if item.rule_id == RULE_ID)
    assert [item.subject for item in findings] == [
        "J1.1: assigned passive return contact is not in connector review",
        "J2.1: assigned passive return contact is not in connector review",
    ]
    assert not any(item.rule_id == "net.numbered_returns" for item in cli.findings)
    assert all(item.evidence["recognized_return_role"] == ("ground/return",) for item in findings)
    assert all(
        item.evidence["native_netlist_sha256"] == (digest(native.parent / "netlist.xml"),)
        for item in findings
    )
    rule = next(item for item in cli.rule_catalog.rules if item.rule_id == RULE_ID)
    assert rule.implementation_owner == IMPLEMENTATION_OWNER


@pytest.mark.design_lint_rule(rule_id=RULE_ID)
def test_rule_off_does_not_complete_connector_inventory_coverage(tmp_path: Path) -> None:
    policy = DesignLintPolicy(
        rules=(
            DesignLintRuleOverride(
                rule_id=RULE_ID,
                mode="off",
                reason="Synthetic project suppresses this return pinout prompt",
            ),
        )
    )
    root, native = _project(tmp_path, policy)

    process = run_design_lint_cli(tmp_path, root, native)
    assert process.returncode in {0, 1}, process.stderr + process.stdout
    cli = DesignLintReport.model_validate_json(process.stdout)
    mcp = inspect_design_lint_mcp(root, native)
    findings = tuple(item for item in cli.findings if item.rule_id == RULE_ID)

    assert semantic_design_lint_report(cli) == semantic_design_lint_report(mcp)
    assert cli.status == "REVIEW"
    assert len(findings) == 2
    assert all(item.mode == "off" and item.disposition == "RULE_OFF" for item in findings)
    assert cli.connector_coverage is not None
    assert cli.connector_coverage.status == "UNDECLARED"
