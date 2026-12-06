"""Verify open active connector pin review matches between CLI and MCP."""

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
from tests.design_lint_fixtures.connector_unreviewed_pinout import (
    unreviewed_connector_pinout_netlist,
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

RULE_ID = "connector.unreviewed_open_active_contact"
IMPLEMENTATION_OWNER = (
    "kicad_tooling/hwrepo/design_lint_connectors_unreviewed_open_active_contact.py#"
    "unreviewed_open_active_contact_candidates"
)


def _project(tmp_path: Path, policy: DesignLintPolicy):
    root, native = synthetic_design_lint_project(tmp_path, parity_design_lint_policy(policy))
    install_connector_inventory_review(root)
    observed = unreviewed_connector_pinout_netlist(
        electrical_type="input",
        connected=False,
    )
    install_synthetic_netlist(native, contract_netlist_xml(observed))
    return root, native


def _run_both_surfaces(tmp_path: Path, policy: DesignLintPolicy) -> DesignLintReport:
    root, native = _project(tmp_path, policy)
    process = run_design_lint_cli(tmp_path, root, native)
    assert process.returncode in {0, 1}, process.stderr + process.stdout
    cli = DesignLintReport.model_validate_json(process.stdout)
    mcp = inspect_design_lint_mcp(root, native)
    assert semantic_design_lint_report(cli) == semantic_design_lint_report(mcp)
    return cli


def test_unreviewed_open_active_contact_matches_between_cli_and_mcp(tmp_path: Path) -> None:
    report = _run_both_surfaces(tmp_path, DesignLintPolicy())

    assert report.status == "REVIEW"
    findings = tuple(item for item in report.findings if item.rule_id == RULE_ID)
    assert [item.subject for item in findings] == [
        "J1.1: open active connector contact is not in connector review"
    ]
    assert report.netlist_sha256 is not None
    assert findings[0].evidence["native_netlist_sha256"] == (report.netlist_sha256,)
    rule = next(item for item in report.rule_catalog.rules if item.rule_id == RULE_ID)
    assert rule.implementation_owner == IMPLEMENTATION_OWNER


@pytest.mark.parametrize("mode", ("off", "block"))
def test_rule_policy_is_applied_identically_on_both_surfaces(
    tmp_path: Path,
    mode: str,
) -> None:
    policy = DesignLintPolicy(
        rules=(
            DesignLintRuleOverride(
                rule_id=RULE_ID,
                mode=mode,
                reason=f"Synthetic project explicitly sets the open-pin review mode to {mode}",
            ),
        )
    )

    report = _run_both_surfaces(tmp_path, policy)

    findings = tuple(item for item in report.findings if item.rule_id == RULE_ID)
    assert len(findings) == 1
    assert findings[0].mode == mode
    if mode == "off":
        assert report.status == "REVIEW"
        assert findings[0].disposition == "RULE_OFF"
        assert report.connector_coverage is not None
        assert report.connector_coverage.status == "UNDECLARED"
    else:
        assert report.status == "FAIL"
