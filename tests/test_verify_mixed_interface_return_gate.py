"""Verify mixed-interface return review reaches project and CI gates."""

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
    pytest.mark.interface_lint,
    pytest.mark.return_path_lint,
]

RULE_ID = "connector.repeated_pin_function"
FIXTURES = Path(__file__).parent / "fixtures/design_lint/mixed-interface-return-peers"


@pytest.fixture
def mixed_interface_project(tmp_path: Path) -> Path:
    root = create_connector_lint_project(tmp_path / "repository")
    shutil.copyfile(FIXTURES / "interfaces.json", root / "catalog/interfaces.json")
    reviews = read_model(FIXTURES / "connector-reviews.json", ConnectorReviewsDocument)
    manifest_path = root / "examples/projects/controller/project.json"
    manifest = read_model(manifest_path, ProjectManifest)
    interface_ids = tuple(
        sorted({item.interface_id for item in reviews.connector_reviews if item.interface_id})
    )
    write_model(
        manifest_path,
        manifest.model_copy(
            update={
                "interfaces": interface_ids,
                "connector_reviews": reviews.connector_reviews,
                "connector_inventory_review": reviews.inventory_review,
            }
        ),
    )
    base_policy = connector_lint_policy()
    policy = base_policy.model_copy(
        update={
            "rules": (
                *base_policy.rules,
                DesignLintRuleOverride(
                    rule_id="bus.serial_unmapped_peer",
                    mode="off",
                    reason="Synthetic return gate leaves serial protocol mapping out of scope",
                ),
                DesignLintRuleOverride(
                    rule_id="protection.unreviewed_interface_pin",
                    mode="off",
                    reason="Synthetic return gate leaves external protection review out of scope",
                ),
                DesignLintRuleOverride(
                    rule_id="signal.named_pair_without_reviewed_requirement",
                    mode="off",
                    reason="Synthetic return gate leaves USB signal-pair requirements out of scope",
                ),
            )
        }
    )
    clear_connectivity_expectations(root, design_lint=policy)
    return root


@pytest.mark.design_lint_rule(rule_id=RULE_ID)
def test_mixed_usb_serial_split_return_reaches_verify_and_ci_with_complete_review(
    mixed_interface_project: Path,
) -> None:
    result = verify_with_synthetic_connector_evidence(
        mixed_interface_project,
        scenario="two-usb-one-serial-split-return-fault",
    )

    assert result.status == "FAIL", result.error
    assert result.design_lint is not None
    assert result.design_lint.status == "REVIEW"
    assert result.design_lint.connector_coverage is not None
    assert result.design_lint.connector_coverage.status == "COMPLETE"
    finding = next(item for item in result.design_lint.findings if item.rule_id == RULE_ID)
    assert finding.subject == "multiple connector symbols: ground/return"
    assert finding.evidence["J1.3"] == ("COMMON_RETURN",)
    assert finding.evidence["J2.3"] == ("COMMON_RETURN",)
    assert finding.evidence["J3.3"] == ("USB2_RETURN",)
    assert finding.mode == "review"
    assert finding.disposition == "OPEN"

    ci = check_ci_with_synthetic_connector_evidence(
        mixed_interface_project,
        "mixed-interface-return-fault",
        scenario="two-usb-one-serial-split-return-fault",
    )
    assert ci.status == "FAIL"
    summary = read_model(
        mixed_interface_project / "build/mixed-interface-return-fault/controller/summary.json",
        ValidationSummary,
    )
    assert summary.checks["design_lint"].status == "FAIL"
    report = read_model(
        mixed_interface_project / "build/mixed-interface-return-fault/controller/design-lint.json",
        DesignLintReport,
    )
    assert report.connector_coverage is not None
    assert report.connector_coverage.status == "COMPLETE"
    assert RULE_ID in {item.rule_id for item in report.findings}


@pytest.mark.design_lint_rule(rule_id=RULE_ID)
def test_mixed_usb_serial_common_return_control_passes_verify_and_ci(
    mixed_interface_project: Path,
) -> None:
    result = verify_with_synthetic_connector_evidence(
        mixed_interface_project,
        scenario="two-usb-one-serial-common-return-control",
    )

    assert result.status == "PASS", result.error
    assert result.design_lint is not None
    assert result.design_lint.status == "PASS"
    assert result.design_lint.connector_coverage is not None
    assert result.design_lint.connector_coverage.status == "COMPLETE"
    assert RULE_ID not in {item.rule_id for item in result.design_lint.findings}

    ci = check_ci_with_synthetic_connector_evidence(
        mixed_interface_project,
        "mixed-interface-return-control",
        scenario="two-usb-one-serial-common-return-control",
    )
    assert ci.status == "PASS"
    summary = read_model(
        mixed_interface_project / "build/mixed-interface-return-control/controller/summary.json",
        ValidationSummary,
    )
    assert summary.checks["design_lint"].status == "PASS"
    report = read_model(
        mixed_interface_project
        / "build/mixed-interface-return-control/controller/design-lint.json",
        DesignLintReport,
    )
    assert report.connector_coverage is not None
    assert report.connector_coverage.status == "COMPLETE"
    assert RULE_ID not in {item.rule_id for item in report.findings}
