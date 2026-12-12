"""Verify mixed-interface return review reaches project and CI gates."""

from __future__ import annotations

import shutil
from pathlib import Path

import pytest

from kicad_tooling.hwrepo.connector_coverage_models import ConnectorReviewsDocument
from kicad_tooling.hwrepo.contracts import read_model, write_model
from kicad_tooling.hwrepo.models import (
    DesignLintIgnore,
    DesignLintReport,
    DesignLintRuleOverride,
    ProjectManifest,
    ProjectTestContract,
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


@pytest.mark.design_lint_rule(rule_id=RULE_ID)
def test_project_exact_ignore_clears_only_the_reviewed_return_observation(
    mixed_interface_project: Path,
) -> None:
    initial = verify_with_synthetic_connector_evidence(
        mixed_interface_project,
        scenario="two-usb-one-serial-split-return-fault",
    )
    assert initial.design_lint is not None
    original_finding = next(
        item for item in initial.design_lint.findings if item.rule_id == RULE_ID
    )

    contract_path = mixed_interface_project / "examples/projects/controller/tests/contract.json"
    contract = read_model(contract_path, ProjectTestContract)
    assert contract.design_lint is not None
    ignore = DesignLintIgnore(
        rule_id=RULE_ID,
        fingerprint=original_finding.fingerprint,
        reason="Synthetic project review accepts this exact mapped return assignment",
    )
    write_model(
        contract_path,
        contract.model_copy(
            update={
                "design_lint": contract.design_lint.model_copy(
                    update={"ignores": (*contract.design_lint.ignores, ignore)}
                )
            }
        ),
    )

    accepted = verify_with_synthetic_connector_evidence(
        mixed_interface_project,
        scenario="two-usb-one-serial-split-return-fault",
    )
    assert accepted.status == "PASS", accepted.error
    assert accepted.design_lint is not None
    assert accepted.design_lint.status == "PASS"
    accepted_finding = next(
        item for item in accepted.design_lint.findings if item.rule_id == RULE_ID
    )
    assert accepted_finding.mode == "review"
    assert accepted_finding.disposition == "IGNORED"
    assert accepted_finding.fingerprint == ignore.fingerprint

    accepted_ci = check_ci_with_synthetic_connector_evidence(
        mixed_interface_project,
        "mixed-interface-return-exact-ignore",
        scenario="two-usb-one-serial-split-return-fault",
    )
    assert accepted_ci.status == "PASS"
    accepted_summary = read_model(
        mixed_interface_project
        / "build/mixed-interface-return-exact-ignore/controller/summary.json",
        ValidationSummary,
    )
    assert accepted_summary.checks["design_lint"].status == "PASS"
    accepted_report = read_model(
        mixed_interface_project
        / "build/mixed-interface-return-exact-ignore/controller/design-lint.json",
        DesignLintReport,
    )
    ignored_report_finding = next(
        item for item in accepted_report.findings if item.rule_id == RULE_ID
    )
    assert ignored_report_finding.disposition == "IGNORED"

    changed = verify_with_synthetic_connector_evidence(
        mixed_interface_project,
        scenario="two-usb-one-serial-reassigned-split-return-fault",
    )
    assert changed.status == "FAIL", changed.error
    assert changed.design_lint is not None
    assert changed.design_lint.status == "REVIEW"
    changed_finding = next(item for item in changed.design_lint.findings if item.rule_id == RULE_ID)
    assert changed_finding.fingerprint != ignore.fingerprint
    assert changed_finding.evidence["J1.3"] == ("COMMON_RETURN",)
    assert changed_finding.evidence["J2.3"] == ("SERIAL_RETURN",)
    assert changed_finding.evidence["J3.3"] == ("COMMON_RETURN",)
    assert changed_finding.disposition == "OPEN"

    changed_ci = check_ci_with_synthetic_connector_evidence(
        mixed_interface_project,
        "mixed-interface-return-stale-ignore",
        scenario="two-usb-one-serial-reassigned-split-return-fault",
    )
    assert changed_ci.status == "FAIL"
    changed_summary = read_model(
        mixed_interface_project
        / "build/mixed-interface-return-stale-ignore/controller/summary.json",
        ValidationSummary,
    )
    assert changed_summary.checks["design_lint"].status == "FAIL"
    changed_report = read_model(
        mixed_interface_project
        / "build/mixed-interface-return-stale-ignore/controller/design-lint.json",
        DesignLintReport,
    )
    assert any(
        item.rule_id == RULE_ID and item.disposition == "OPEN" for item in changed_report.findings
    )
