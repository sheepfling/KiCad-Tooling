"""Verify crossed USB data-pair review reaches the project and CI gates."""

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
    pytest.mark.interface_lint,
]

RULE_ID = "bus.usb_peer_data_pair_crossed"
FIXTURES = Path(__file__).parent / "fixtures/design_lint/usb-data-pair-crossing-gate"


@pytest.fixture
def usb_crossing_project(tmp_path: Path) -> Path:
    root = create_connector_lint_project(tmp_path / "repository")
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
    base_policy = connector_lint_policy()
    policy = base_policy.model_copy(
        update={
            "rules": (
                *base_policy.rules,
                DesignLintRuleOverride(
                    rule_id="protection.unreviewed_interface_pin",
                    mode="off",
                    reason="Synthetic USB pair gate isolates data-polarity review",
                ),
            )
        }
    )
    clear_connectivity_expectations(root, design_lint=policy)
    return root


@pytest.mark.design_lint_rule(rule_id=RULE_ID)
def test_crossed_usb_pair_reaches_verify_and_ci_with_empty_connectivity_contract(
    usb_crossing_project: Path,
) -> None:
    result = verify_with_synthetic_connector_evidence(
        usb_crossing_project,
        scenario="usb-data-pair-crossed-fault",
    )

    assert result.status == "FAIL", result.error
    assert result.design_lint is not None
    assert result.design_lint.status == "REVIEW"
    assert result.design_lint.connector_coverage is not None
    assert result.design_lint.connector_coverage.status == "COMPLETE"
    finding = next(item for item in result.design_lint.findings if item.rule_id == RULE_ID)
    assert finding.mode == "review"
    assert finding.disposition == "OPEN"
    assert finding.subject == "J1 / U1: USB 2.0 data pair is crossed"
    assert finding.evidence["connector_positive_net"] == ("DATA_A",)
    assert finding.evidence["connector_negative_net"] == ("DATA_B",)

    ci = check_ci_with_synthetic_connector_evidence(
        usb_crossing_project,
        "usb-data-pair-crossed-fault",
        scenario="usb-data-pair-crossed-fault",
    )
    assert ci.status == "FAIL"
    summary = read_model(
        usb_crossing_project / "build/usb-data-pair-crossed-fault/controller/summary.json",
        ValidationSummary,
    )
    assert summary.checks["design_lint"].status == "FAIL"
    report = read_model(
        usb_crossing_project / "build/usb-data-pair-crossed-fault/controller/design-lint.json",
        DesignLintReport,
    )
    assert report.connector_coverage is not None
    assert report.connector_coverage.status == "COMPLETE"
    assert RULE_ID in {item.rule_id for item in report.findings}


@pytest.mark.design_lint_rule(rule_id=RULE_ID)
def test_correct_usb_pair_passes_verify_and_ci(usb_crossing_project: Path) -> None:
    result = verify_with_synthetic_connector_evidence(
        usb_crossing_project,
        scenario="usb-data-pair-crossed-control",
    )

    assert result.status == "PASS", result.error
    assert result.design_lint is not None
    assert result.design_lint.status == "PASS"
    assert result.design_lint.connector_coverage is not None
    assert result.design_lint.connector_coverage.status == "COMPLETE"
    assert RULE_ID not in {item.rule_id for item in result.design_lint.findings}

    ci = check_ci_with_synthetic_connector_evidence(
        usb_crossing_project,
        "usb-data-pair-crossed-control",
        scenario="usb-data-pair-crossed-control",
    )
    assert ci.status == "PASS"
    summary = read_model(
        usb_crossing_project / "build/usb-data-pair-crossed-control/controller/summary.json",
        ValidationSummary,
    )
    assert summary.checks["design_lint"].status == "PASS"
    report = read_model(
        usb_crossing_project / "build/usb-data-pair-crossed-control/controller/design-lint.json",
        DesignLintReport,
    )
    assert report.connector_coverage is not None
    assert report.connector_coverage.status == "COMPLETE"
    assert RULE_ID not in {item.rule_id for item in report.findings}
