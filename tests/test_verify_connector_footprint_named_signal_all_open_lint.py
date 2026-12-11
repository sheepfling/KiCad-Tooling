"""Verify footprint-alias all-open signal review reaches project gates."""

from __future__ import annotations

from pathlib import Path
from unittest.mock import patch

import pytest

from kicad_tooling.check_all import check_all
from kicad_tooling.hwrepo.contracts import read_model
from kicad_tooling.hwrepo.models import DesignLintReport, ValidationSummary
from kicad_tooling.hwrepo.native_project_check_models import NativeProjectCheckRequest
from kicad_tooling.hwrepo.native_project_validation_models import NativeProjectValidationRequest
from kicad_tooling.verify import verify
from tests.component_peer_power_assignment_support import peer_pin_netlist_xml
from tests.connector_footprint_peer_support import named_signal_all_open_netlist
from tests.verify_design_lint_support import (
    clear_connectivity_expectations,
    connector_lint_policy,
    create_connector_lint_project,
    synthetic_native_netlist,
)
from tests.verify_support import runner_environment

pytestmark = [
    pytest.mark.template_checkout,
    pytest.mark.design_lint,
    pytest.mark.connector_lint,
    pytest.mark.interface_lint,
]

RULE_ID = "connector.footprint_named_signal_all_open"


@pytest.fixture
def synthetic_project(tmp_path: Path) -> Path:
    root = create_connector_lint_project(tmp_path / "repository")
    clear_connectivity_expectations(root, design_lint=connector_lint_policy())
    return root


def _netlist_xml(*, fault: bool) -> bytes:
    assignments = (None, None) if fault else ("UART_TX", "UART_TX")
    observed = named_signal_all_open_netlist(target_assignments=assignments)
    return peer_pin_netlist_xml(observed).encode("utf-8")


def _verify_with_synthetic_evidence(root: Path, *, fault: bool):
    netlist = _netlist_xml(fault=fault)

    def run_native(project_root: Path, request: NativeProjectCheckRequest):
        return synthetic_native_netlist(
            project_root,
            request.output,
            request.cli,
            request.project_ids or (),
            netlist,
        )

    with (
        runner_environment("10.0.0"),
        patch(
            "kicad_tooling.hwrepo.project_verification.run_native_project_check",
            side_effect=run_native,
        ),
    ):
        return verify(root, "controller", depth="native", runner="local")


def _check_ci_with_synthetic_evidence(root: Path, name: str, *, fault: bool):
    netlist = _netlist_xml(fault=fault)

    def validate(project_root: Path, request: NativeProjectValidationRequest):
        synthetic_native_netlist(
            project_root,
            request.output.parent,
            request.cli,
            ("controller",),
            netlist,
        )
        return read_model(request.output / "summary.json", ValidationSummary)

    with patch(
        "kicad_tooling.hwrepo.native_project_check.validate_project",
        side_effect=validate,
    ):
        return check_all(
            root,
            root / "build" / name,
            "synthetic-kicad-cli",
            ["controller"],
        )


def _assert_signal_review(report: DesignLintReport, *, fault: bool) -> None:
    findings = tuple(item for item in report.findings if item.rule_id == RULE_ID)
    if not fault:
        assert findings == ()
        return

    assert report.status == "REVIEW"
    assert len(findings) == 1
    finding = findings[0]
    assert finding.mode == "review"
    assert finding.disposition == "OPEN"
    assert finding.subject == (
        "Synthetic two-contact connector [Synthetic:Connector_2x1] pin 2 (UART_TX)"
    )
    assert finding.evidence["assignments"] == (
        "J1.2=<unassigned>",
        "J2.2=<unassigned>",
    )
    assert finding.evidence["pin_electrical_type"] == ("output",)
    assert finding.evidence["common_anchor_pin_numbers"] == ("1",)
    assert "unused or isolated signal may be intentional" in finding.message


@pytest.mark.design_lint_rule(rule_id=RULE_ID)
def test_named_footprint_signal_all_open_reaches_verify_and_ci(
    synthetic_project: Path,
) -> None:
    result = _verify_with_synthetic_evidence(synthetic_project, fault=True)

    assert result.status == "FAIL", result.error
    assert result.design_lint is not None
    _assert_signal_review(result.design_lint, fault=True)

    ci = _check_ci_with_synthetic_evidence(
        synthetic_project,
        "connector-footprint-named-signal-all-open-fault",
        fault=True,
    )
    assert ci.status == "FAIL"
    output = synthetic_project / "build/connector-footprint-named-signal-all-open-fault/controller"
    summary = read_model(output / "summary.json", ValidationSummary)
    assert summary.checks["design_lint"].status == "FAIL"
    report = read_model(output / "design-lint.json", DesignLintReport)
    _assert_signal_review(report, fault=True)


@pytest.mark.design_lint_rule(rule_id=RULE_ID)
def test_common_footprint_signal_all_open_control_stays_quiet_in_verify_and_ci(
    synthetic_project: Path,
) -> None:
    result = _verify_with_synthetic_evidence(synthetic_project, fault=False)

    assert result.status == "FAIL", result.error
    assert result.design_lint is not None
    _assert_signal_review(result.design_lint, fault=False)

    ci = _check_ci_with_synthetic_evidence(
        synthetic_project,
        "connector-footprint-named-signal-all-open-control",
        fault=False,
    )
    assert ci.status == "FAIL"
    output = (
        synthetic_project / "build/connector-footprint-named-signal-all-open-control/controller"
    )
    summary = read_model(output / "summary.json", ValidationSummary)
    assert summary.checks["design_lint"].status == "FAIL"
    report = read_model(output / "design-lint.json", DesignLintReport)
    _assert_signal_review(report, fault=False)
