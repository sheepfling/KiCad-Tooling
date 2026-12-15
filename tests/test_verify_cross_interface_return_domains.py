"""Verify cross-interface return-domain review reaches both project gates."""

from __future__ import annotations

from pathlib import Path

import pytest

from kicad_tooling.hwrepo.contracts import read_model
from kicad_tooling.hwrepo.models import (
    DesignLintReport,
    DesignLintRuleOverride,
    ValidationSummary,
)
from tests.verify_design_lint_support import (
    check_ci_with_synthetic_connector_evidence,
    clear_connectivity_expectations,
    connector_lint_policy,
    create_connector_lint_project,
    verify_with_synthetic_connector_evidence,
)

pytestmark = [
    pytest.mark.template_checkout,
    pytest.mark.design_lint,
    pytest.mark.connector_lint,
    pytest.mark.return_path_lint,
    pytest.mark.rule_gate_integrity,
]

RULE_ID = "connector.return_domains_across_interfaces"


@pytest.fixture
def synthetic_project(tmp_path: Path) -> Path:
    root = create_connector_lint_project(tmp_path / "repository")
    policy = connector_lint_policy()
    review_rule = DesignLintRuleOverride(
        rule_id=RULE_ID,
        mode="review",
        reason="Synthetic project explicitly requests review of cross-interface return domains",
    )
    clear_connectivity_expectations(
        root,
        design_lint=policy.model_copy(update={"rules": (*policy.rules, review_rule)}),
    )
    return root


@pytest.mark.design_lint_rule(rule_id=RULE_ID)
def test_split_cross_interface_returns_survive_verify_and_check_all(
    synthetic_project: Path,
) -> None:
    result = verify_with_synthetic_connector_evidence(
        synthetic_project,
        scenario="three-interface-return-split-fault",
    )

    assert result.status == "FAIL", result.error
    assert result.design_lint is not None
    assert result.design_lint.status == "REVIEW"
    assert result.design_lint.connector_coverage is not None
    assert result.design_lint.connector_coverage.status == "UNDECLARED"
    finding = next(item for item in result.design_lint.findings if item.rule_id == RULE_ID)
    assert finding.subject == "connector return domains across different interface identities"
    assert finding.evidence == {
        "RS485_RETURN": ("J3.2",),
        "UART_0V": ("J2.2",),
        "USB_GND": ("J1.2",),
    }
    assert finding.mode == "review"
    assert finding.disposition == "OPEN"

    output_name = "cross-interface-return-domain-fault"
    ci = check_ci_with_synthetic_connector_evidence(
        synthetic_project,
        output_name,
        scenario="three-interface-return-split-fault",
    )
    assert ci.status == "FAIL"
    summary = read_model(
        synthetic_project / f"build/{output_name}/controller/summary.json",
        ValidationSummary,
    )
    assert summary.checks["design_lint"].status == "FAIL"
    report = read_model(
        synthetic_project / f"build/{output_name}/controller/design-lint.json",
        DesignLintReport,
    )
    assert report.connector_coverage is not None
    assert report.connector_coverage.status == "UNDECLARED"
    assert any(item.rule_id == RULE_ID and item.disposition == "OPEN" for item in report.findings)


@pytest.mark.design_lint_rule(rule_id=RULE_ID)
def test_common_cross_interface_returns_clear_review_without_claiming_coverage(
    synthetic_project: Path,
) -> None:
    result = verify_with_synthetic_connector_evidence(
        synthetic_project,
        scenario="three-interface-return-common-control",
    )

    assert result.status == "FAIL", result.error
    assert result.design_lint is not None
    assert result.design_lint.connector_coverage is not None
    assert result.design_lint.connector_coverage.status == "UNDECLARED"
    assert RULE_ID not in {item.rule_id for item in result.design_lint.findings}

    output_name = "cross-interface-return-domain-control"
    ci = check_ci_with_synthetic_connector_evidence(
        synthetic_project,
        output_name,
        scenario="three-interface-return-common-control",
    )
    assert ci.status == "FAIL"
    summary = read_model(
        synthetic_project / f"build/{output_name}/controller/summary.json",
        ValidationSummary,
    )
    assert summary.checks["design_lint"].status == "FAIL"
    report = read_model(
        synthetic_project / f"build/{output_name}/controller/design-lint.json",
        DesignLintReport,
    )
    assert report.connector_coverage is not None
    assert report.connector_coverage.status == "UNDECLARED"
    assert RULE_ID not in {item.rule_id for item in report.findings}
