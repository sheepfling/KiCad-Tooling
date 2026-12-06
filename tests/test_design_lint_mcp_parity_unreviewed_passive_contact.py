"""Verify passive connector contact pinout review matches across CLI and MCP."""

from __future__ import annotations

from pathlib import Path

import pytest

from kicad_tooling.hwrepo.design_lint_finding_models import DesignLintRuleOverride
from kicad_tooling.hwrepo.design_lint_policy_models import DesignLintPolicy
from kicad_tooling.hwrepo.design_lint_report_models import DesignLintReport
from tests.connector_unreviewed_power_parity_support import (
    inspect_design_lint_mcp,
    install_connector_inventory_review,
)
from tests.design_lint_fixtures.connector_unreviewed_passive_contact import (
    passive_contact_connector_netlist,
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
    pytest.mark.evidence_lint,
    pytest.mark.parity_lint,
    pytest.mark.slow,
]

RULE_ID = "connector.unreviewed_passive_contact_assignment"
IMPLEMENTATION_OWNER = (
    "kicad_tooling/hwrepo/design_lint_connectors_unreviewed_passive_contact.py#"
    "unreviewed_passive_contact_candidates"
)


def _project(tmp_path: Path, policy: DesignLintPolicy):
    root, native = synthetic_design_lint_project(tmp_path, parity_design_lint_policy(policy))
    install_connector_inventory_review(root)
    install_synthetic_netlist(native, contract_netlist_xml(passive_contact_connector_netlist()))
    return root, native


def _run_both_surfaces(tmp_path: Path, policy: DesignLintPolicy) -> DesignLintReport:
    root, native = _project(tmp_path, policy)
    process = run_design_lint_cli(tmp_path, root, native)
    assert process.returncode in {0, 1}, process.stderr + process.stdout
    cli = DesignLintReport.model_validate_json(process.stdout)
    mcp = inspect_design_lint_mcp(root, native)
    assert semantic_design_lint_report(cli) == semantic_design_lint_report(mcp)
    return cli


@pytest.mark.design_lint_rule(rule_id=RULE_ID)
def test_unreviewed_passive_contact_prompt_matches_between_cli_and_mcp(
    tmp_path: Path,
) -> None:
    cli = _run_both_surfaces(tmp_path, DesignLintPolicy())

    assert cli.status == "REVIEW"
    findings = tuple(item for item in cli.findings if item.rule_id == RULE_ID)
    assert [item.subject for item in findings] == [
        "J1.1: assigned passive connector contact is not in connector review"
    ]
    assert cli.netlist_sha256 is not None
    assert findings[0].evidence["native_netlist_sha256"] == (cli.netlist_sha256,)
    rule = next(item for item in cli.rule_catalog.rules if item.rule_id == RULE_ID)
    assert rule.implementation_owner == IMPLEMENTATION_OWNER


@pytest.mark.design_lint_rule(rule_id=RULE_ID)
def test_rule_off_keeps_connector_coverage_gap_visible(tmp_path: Path) -> None:
    policy = DesignLintPolicy(
        rules=(
            DesignLintRuleOverride(
                rule_id=RULE_ID,
                mode="off",
                reason="Synthetic project explicitly suppresses this pinout prompt",
            ),
        )
    )

    cli = _run_both_surfaces(tmp_path, policy)

    assert cli.status == "REVIEW"
    findings = tuple(item for item in cli.findings if item.rule_id == RULE_ID)
    assert len(findings) == 1
    assert findings[0].mode == "off"
    assert findings[0].disposition == "RULE_OFF"
    assert cli.connector_coverage is not None
    assert cli.connector_coverage.status == "UNDECLARED"
