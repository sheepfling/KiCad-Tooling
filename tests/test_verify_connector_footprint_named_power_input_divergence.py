"""Carry split named connector power-input review through project gates."""

from __future__ import annotations

import shutil
from pathlib import Path

import pytest

from kicad_tooling.hwrepo.connector_coverage_models import ConnectorReviewsDocument
from kicad_tooling.hwrepo.contracts import read_model, write_model
from kicad_tooling.hwrepo.models import (
    DesignLintReport,
    DesignLintRuleOverride,
    ProjectManifest,
    ProjectTestContract,
    ValidationSummary,
)
from tests.verify_peer_power_pin_support import (
    check_ci_with_peer_power_pin_evidence,
    create_peer_power_pin_lint_project,
    verify_peer_power_pin_evidence,
)

pytestmark = [
    pytest.mark.template_checkout,
    pytest.mark.design_lint,
    pytest.mark.connector_lint,
    pytest.mark.power_lint,
]

RULE_ID = "connector.footprint_named_power_input_assignment_divergence"
SCENARIO = "connector-footprint-named-input-divergence"
FIXTURES = Path(__file__).parent / "fixtures/design_lint/connector-power-input-divergence-gate"


@pytest.fixture
def synthetic_project(tmp_path: Path) -> Path:
    root = create_peer_power_pin_lint_project(tmp_path / "repository")
    shutil.copyfile(FIXTURES / "interfaces.json", root / "catalog/interfaces.json")
    reviews = read_model(FIXTURES / "connector-reviews.json", ConnectorReviewsDocument)
    manifest_path = root / "examples/projects/controller/project.json"
    manifest = read_model(manifest_path, ProjectManifest)
    write_model(
        manifest_path,
        manifest.model_copy(
            update={
                "interfaces": tuple(
                    sorted(
                        {
                            item.interface_id
                            for item in reviews.connector_reviews
                            if item.interface_id
                        }
                    )
                ),
                "connector_reviews": reviews.connector_reviews,
                "connector_inventory_review": reviews.inventory_review,
            }
        ),
    )
    contract_path = root / "examples/projects/controller/tests/contract.json"
    contract = read_model(contract_path, ProjectTestContract)
    policy = contract.design_lint
    assert policy is not None
    write_model(
        contract_path,
        contract.model_copy(
            update={
                "design_lint": policy.model_copy(
                    update={
                        "rules": (
                            *policy.rules,
                            DesignLintRuleOverride(
                                rule_id="protection.unreviewed_interface_pin",
                                mode="off",
                                reason="Synthetic connector power-input gate isolates peer-assignment review",
                            ),
                        )
                    }
                )
            }
        ),
    )
    return root


def _assert_gate_report(report: DesignLintReport, *, fault: bool) -> None:
    findings = tuple(item for item in report.findings if item.rule_id == RULE_ID)
    coverage = report.connector_peer_pin_coverage
    assert coverage is not None
    alias = coverage.footprint_alias_coverage
    assert report.connector_coverage is not None
    assert report.connector_coverage.status == "COMPLETE"

    if fault:
        assert alias.status == "EVALUATED"
        assert alias.named_power_input_different_assignment_pin_group_count == 1
        assert report.status == "REVIEW"
        assert len(findings) == 1
        finding = findings[0]
        assert finding.mode == "review"
        assert finding.disposition == "OPEN"
        assert finding.evidence["assignments"] == ("J1.2=BIAS_A", "J2.2=BIAS_B")
        assert finding.evidence["common_anchor_pin_numbers"] == ("1",)
        assert "does not prove the assignments are wrong" in finding.message
        assert alias.named_power_input_divergence_finding_count == 1
        return

    assert alias.status == "NO_DIVERGENT_ASSIGNMENTS"
    assert alias.named_power_input_different_assignment_pin_group_count == 0
    assert report.status == "PASS"
    assert findings == ()
    assert alias.named_power_input_divergence_finding_count == 0


@pytest.mark.design_lint_rule(rule_id=RULE_ID)
def test_split_named_power_input_reaches_verify_and_check_all(synthetic_project: Path) -> None:
    result = verify_peer_power_pin_evidence(
        synthetic_project,
        scenario=SCENARIO,
        fault=True,
    )
    assert result.status == "FAIL", result.error
    assert result.design_lint is not None
    _assert_gate_report(result.design_lint, fault=True)

    ci = check_ci_with_peer_power_pin_evidence(
        synthetic_project,
        "connector-footprint-named-power-input-divergence-fault",
        scenario=SCENARIO,
        fault=True,
    )
    output = (
        synthetic_project
        / "build/connector-footprint-named-power-input-divergence-fault/controller"
    )
    summary = read_model(output / "summary.json", ValidationSummary)
    assert ci.status == "FAIL"
    assert summary.checks["design_lint"].status == "FAIL"
    _assert_gate_report(read_model(output / "design-lint.json", DesignLintReport), fault=True)


@pytest.mark.design_lint_rule(rule_id=RULE_ID)
def test_common_named_power_input_control_stays_quiet_in_verify_and_check_all(
    synthetic_project: Path,
) -> None:
    result = verify_peer_power_pin_evidence(
        synthetic_project,
        scenario=SCENARIO,
        fault=False,
    )
    assert result.status == "PASS", result.error
    assert result.design_lint is not None
    _assert_gate_report(result.design_lint, fault=False)

    ci = check_ci_with_peer_power_pin_evidence(
        synthetic_project,
        "connector-footprint-named-power-input-divergence-control",
        scenario=SCENARIO,
        fault=False,
    )
    output = (
        synthetic_project
        / "build/connector-footprint-named-power-input-divergence-control/controller"
    )
    summary = read_model(output / "summary.json", ValidationSummary)
    assert ci.status == "PASS"
    assert summary.checks["design_lint"].status == "PASS"
    _assert_gate_report(read_model(output / "design-lint.json", DesignLintReport), fault=False)
