"""Verify repeated connector power-pin review reaches both project gates."""

from __future__ import annotations

from pathlib import Path

import pytest

from kicad_tooling.hwrepo.contracts import read_model
from kicad_tooling.hwrepo.models import DesignLintReport, ValidationSummary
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
    pytest.mark.power_lint,
]


@pytest.fixture
def synthetic_project(tmp_path: Path) -> Path:
    root = create_connector_lint_project(tmp_path / "repository")
    clear_connectivity_expectations(root, design_lint=connector_lint_policy())
    return root


@pytest.mark.design_lint_rule(rule_id="connector.repeated_pin_function")
def test_open_peer_power_contact_reaches_verify_and_ci(synthetic_project: Path) -> None:
    result = verify_with_synthetic_connector_evidence(
        synthetic_project,
        scenario="three-port-peer-power-fault",
    )

    assert result.status == "FAIL", result.error
    assert result.design_lint is not None
    assert result.design_lint.status == "REVIEW"
    assert result.design_lint.connector_coverage is not None
    assert result.design_lint.connector_coverage.status == "UNDECLARED"
    findings = {item.rule_id: item for item in result.design_lint.findings}
    assert set(findings) == {"connector.repeated_pin_function"}
    assert findings["connector.repeated_pin_function"].evidence == {
        "J1.1": ("USB_VBUS",),
        "J2.1": ("SERIAL_VBUS",),
        "J3.1": (),
    }

    ci = check_ci_with_synthetic_connector_evidence(
        synthetic_project,
        "native-lint-peer-power-fault",
        scenario="three-port-peer-power-fault",
    )
    assert ci.status == "FAIL"
    summary = read_model(
        synthetic_project / "build/native-lint-peer-power-fault/controller/summary.json",
        ValidationSummary,
    )
    assert summary.checks["design_lint"].status == "FAIL"
    report = read_model(
        synthetic_project / "build/native-lint-peer-power-fault/controller/design-lint.json",
        DesignLintReport,
    )
    assert report.connector_coverage is not None
    assert report.connector_coverage.status == "UNDECLARED"
    assert {item.rule_id for item in report.findings} == set(findings)


@pytest.mark.design_lint_rule(rule_id="connector.repeated_pin_function")
def test_common_peer_power_control_stays_quiet_but_unreviewed(synthetic_project: Path) -> None:
    result = verify_with_synthetic_connector_evidence(
        synthetic_project,
        scenario="three-port-peer-power-control",
    )

    assert result.status == "FAIL", result.error
    assert result.design_lint is not None
    assert result.design_lint.connector_coverage is not None
    assert result.design_lint.connector_coverage.status == "UNDECLARED"
    assert "connector.repeated_pin_function" not in {
        item.rule_id for item in result.design_lint.findings
    }

    ci = check_ci_with_synthetic_connector_evidence(
        synthetic_project,
        "native-lint-peer-power-control",
        scenario="three-port-peer-power-control",
    )
    assert ci.status == "FAIL"
    summary = read_model(
        synthetic_project / "build/native-lint-peer-power-control/controller/summary.json",
        ValidationSummary,
    )
    assert summary.checks["design_lint"].status == "FAIL"
    report = read_model(
        synthetic_project / "build/native-lint-peer-power-control/controller/design-lint.json",
        DesignLintReport,
    )
    assert report.connector_coverage is not None
    assert report.connector_coverage.status == "UNDECLARED"
    assert "connector.repeated_pin_function" not in {item.rule_id for item in report.findings}


@pytest.mark.design_lint_rule(rule_id="connector.repeated_pin_function")
@pytest.mark.rule_gate_integrity
def test_cross_interface_vbus_split_reaches_verify_and_ci(synthetic_project: Path) -> None:
    result = verify_with_synthetic_connector_evidence(
        synthetic_project,
        scenario="three-interface-vbus-split-fault",
    )

    assert result.status == "FAIL", result.error
    assert result.design_lint is not None
    assert result.design_lint.status == "REVIEW"
    assert result.design_lint.connector_coverage is not None
    assert result.design_lint.connector_coverage.status == "UNDECLARED"
    finding = next(
        item
        for item in result.design_lint.findings
        if item.rule_id == "connector.repeated_pin_function"
    )
    assert finding.subject == "multiple connector symbols: USB_VBUS"
    assert finding.evidence["J1.1"] == ("USB_VBUS_IN",)
    assert finding.evidence["J2.1"] == ("SERIAL_VBUS_IN",)
    assert finding.evidence["J3.1"] == ("RS485_VBUS_IN",)
    assert finding.mode == "review"
    assert finding.disposition == "OPEN"

    ci = check_ci_with_synthetic_connector_evidence(
        synthetic_project,
        "native-lint-cross-interface-vbus-fault",
        scenario="three-interface-vbus-split-fault",
    )
    assert ci.status == "FAIL"
    summary = read_model(
        synthetic_project / "build/native-lint-cross-interface-vbus-fault/controller/summary.json",
        ValidationSummary,
    )
    assert summary.checks["design_lint"].status == "FAIL"
    report = read_model(
        synthetic_project
        / "build/native-lint-cross-interface-vbus-fault/controller/design-lint.json",
        DesignLintReport,
    )
    assert "connector.repeated_pin_function" in {item.rule_id for item in report.findings}


@pytest.mark.design_lint_rule(rule_id="connector.repeated_pin_function")
@pytest.mark.rule_gate_integrity
def test_common_cross_interface_vbus_control_clears_peer_prompt(
    synthetic_project: Path,
) -> None:
    result = verify_with_synthetic_connector_evidence(
        synthetic_project,
        scenario="three-interface-vbus-common-control",
    )

    assert result.status == "FAIL", result.error
    assert result.design_lint is not None
    assert result.design_lint.connector_coverage is not None
    assert result.design_lint.connector_coverage.status == "UNDECLARED"
    assert "connector.repeated_pin_function" not in {
        item.rule_id for item in result.design_lint.findings
    }

    ci = check_ci_with_synthetic_connector_evidence(
        synthetic_project,
        "native-lint-cross-interface-vbus-control",
        scenario="three-interface-vbus-common-control",
    )
    assert ci.status == "FAIL"
    summary = read_model(
        synthetic_project
        / "build/native-lint-cross-interface-vbus-control/controller/summary.json",
        ValidationSummary,
    )
    assert summary.checks["design_lint"].status == "FAIL"
    report = read_model(
        synthetic_project
        / "build/native-lint-cross-interface-vbus-control/controller/design-lint.json",
        DesignLintReport,
    )
    assert report.connector_coverage is not None
    assert report.connector_coverage.status == "UNDECLARED"
    assert "connector.repeated_pin_function" not in {item.rule_id for item in report.findings}
