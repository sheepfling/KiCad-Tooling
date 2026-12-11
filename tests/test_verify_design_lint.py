"""Verify connector design-lint findings gate native verify and CI flows."""

from __future__ import annotations

from pathlib import Path

import pytest

from kicad_tooling.hwrepo.contracts import read_model, write_model
from kicad_tooling.hwrepo.models import (
    ConnectorInterfaceReview,
    ConnectorInventoryReview,
    DesignLintIgnore,
    DesignLintReport,
    ProjectManifest,
    ProjectTestContract,
    ValidationSummary,
)
from kicad_tooling.verify import format_report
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
]

PEER_RETURN_RULE_ID = "connector.peer_pin_assignment_divergence"


@pytest.fixture
def synthetic_project(tmp_path: Path) -> Path:
    return create_connector_lint_project(tmp_path / "repository")


def test_unreviewed_connector_findings_fail_verify_and_ci(synthetic_project: Path) -> None:
    result = verify_with_synthetic_connector_evidence(synthetic_project)

    assert result.status == "FAIL", result.error
    assert result.design_lint is not None
    assert result.design_lint.status == "REVIEW"
    assert result.design_lint.connector_coverage is not None
    assert result.design_lint.connector_coverage.status == "UNDECLARED"
    assert len(result.design_lint.findings) == 3
    assert (Path(result.run_directory) / "design-lint.json").is_file()

    ci_open = check_ci_with_synthetic_connector_evidence(synthetic_project, "native-lint-open")
    assert ci_open.status == "FAIL"
    ci_summary = read_model(
        synthetic_project / "build/native-lint-open/controller/summary.json", ValidationSummary
    )
    assert ci_summary.checks["design_lint"].status == "FAIL"
    assert ci_summary.status == "FAIL"
    assert (synthetic_project / "build/native-lint-open/controller/design-lint.json").is_file()


def test_empty_connectivity_expectations_still_raise_native_connector_review(
    synthetic_project: Path,
) -> None:
    # A blank pin/net contract is a coverage gap; heuristic review must remain independent.
    contract_path = synthetic_project / "examples/projects/controller/tests/contract.json"
    clear_connectivity_expectations(synthetic_project)

    result = verify_with_synthetic_connector_evidence(synthetic_project)

    assert result.status == "FAIL", result.error
    assert result.portable is not None
    assert result.portable.status == "PASS"
    assert result.native is not None
    assert result.native.status == "PASS"
    assert result.design_lint is not None
    assert result.design_lint.status != "PASS"
    assert result.design_lint.connector_coverage is not None
    assert result.design_lint.connector_coverage.status == "UNDECLARED"
    ground_candidate = next(
        item
        for item in result.design_lint.findings
        if item.rule_id == "connector.repeated_pin_function"
        and item.subject == "Synthetic:Port: ground/return"
    )
    assert ground_candidate.evidence == {"J1.7": ("GND1",), "J2.7": ("GND2",)}
    assert ground_candidate.mode == "review"
    assert ground_candidate.disposition == "OPEN"
    assert "REVIEW connector.repeated_pin_function: Synthetic:Port: ground/return" in format_report(
        result
    )
    unchanged = read_model(contract_path, ProjectTestContract)
    assert unchanged.validation.components == {}
    assert unchanged.validation.nets == {}
    assert unchanged.design_lint is None
    assert (Path(result.run_directory) / "design-lint.json").is_file()


@pytest.mark.design_lint_rule(rule_id="connector.repeated_pin_function")
@pytest.mark.design_lint_rule(rule_id="net.numbered_returns")
def test_four_port_db9_pwm_split_returns_reach_verify_and_ci_with_empty_contract(
    synthetic_project: Path,
) -> None:
    clear_connectivity_expectations(
        synthetic_project,
        design_lint=connector_lint_policy(),
    )

    result = verify_with_synthetic_connector_evidence(
        synthetic_project,
        scenario="four-port-db9-pwm-fault",
    )

    assert result.status == "FAIL", result.error
    assert result.design_lint is not None
    assert result.design_lint.status == "REVIEW"
    assert result.design_lint.connector_coverage is not None
    assert result.design_lint.connector_coverage.status == "UNDECLARED"
    findings = {item.rule_id: item for item in result.design_lint.findings}
    assert set(findings) == {
        "connector.repeated_pin_function",
        "net.numbered_returns",
    }
    assert findings["net.numbered_returns"].evidence == {
        f"0V PWM {port}": (f"J{port}.7", f"J{port}.9") for port in range(1, 5)
    }
    assert len(findings["connector.repeated_pin_function"].evidence) == 8
    assert all(item.mode == "review" and item.disposition == "OPEN" for item in findings.values())

    ci = check_ci_with_synthetic_connector_evidence(
        synthetic_project,
        "native-lint-db9-pwm-fault",
        scenario="four-port-db9-pwm-fault",
    )
    assert ci.status == "FAIL"
    summary = read_model(
        synthetic_project / "build/native-lint-db9-pwm-fault/controller/summary.json",
        ValidationSummary,
    )
    assert summary.checks["design_lint"].status == "FAIL"
    report = read_model(
        synthetic_project / "build/native-lint-db9-pwm-fault/controller/design-lint.json",
        DesignLintReport,
    )
    assert report.connector_coverage is not None
    assert report.connector_coverage.status == "UNDECLARED"
    assert {item.rule_id for item in report.findings} == set(findings)


@pytest.mark.design_lint_rule(rule_id="connector.repeated_pin_function")
@pytest.mark.design_lint_rule(rule_id="net.numbered_returns")
def test_four_port_db9_pwm_common_return_is_quiet_in_verify_and_ci_with_empty_contract(
    synthetic_project: Path,
) -> None:
    clear_connectivity_expectations(
        synthetic_project,
        design_lint=connector_lint_policy(),
    )

    result = verify_with_synthetic_connector_evidence(
        synthetic_project,
        scenario="four-port-db9-pwm-control",
    )

    assert result.status == "FAIL", result.error
    assert result.design_lint is not None
    assert result.design_lint.connector_coverage is not None
    assert result.design_lint.connector_coverage.status == "UNDECLARED"
    assert not {
        item.rule_id
        for item in result.design_lint.findings
        if item.rule_id in {"connector.repeated_pin_function", "net.numbered_returns"}
    }

    ci = check_ci_with_synthetic_connector_evidence(
        synthetic_project,
        "native-lint-db9-pwm-control",
        scenario="four-port-db9-pwm-control",
    )
    assert ci.status == "FAIL"
    summary = read_model(
        synthetic_project / "build/native-lint-db9-pwm-control/controller/summary.json",
        ValidationSummary,
    )
    assert summary.checks["design_lint"].status == "FAIL"
    report = read_model(
        synthetic_project / "build/native-lint-db9-pwm-control/controller/design-lint.json",
        DesignLintReport,
    )
    assert report.connector_coverage is not None
    assert report.connector_coverage.status == "UNDECLARED"
    assert not {
        item.rule_id
        for item in report.findings
        if item.rule_id in {"connector.repeated_pin_function", "net.numbered_returns"}
    }


@pytest.mark.design_lint_rule(rule_id=PEER_RETURN_RULE_ID)
def test_generic_db9_peer_return_split_reaches_verify_and_ci_with_empty_contract(
    synthetic_project: Path,
) -> None:
    clear_connectivity_expectations(
        synthetic_project,
        design_lint=connector_lint_policy(),
    )

    result = verify_with_synthetic_connector_evidence(
        synthetic_project,
        scenario="four-port-db9-peer-return-fault",
    )

    assert result.status == "FAIL", result.error
    assert result.design_lint is not None
    assert result.design_lint.status == "REVIEW"
    assert result.design_lint.connector_coverage is not None
    assert result.design_lint.connector_coverage.status == "UNDECLARED"
    findings = [item for item in result.design_lint.findings if item.rule_id == PEER_RETURN_RULE_ID]
    assert {item.subject for item in findings} == {
        "Synthetic:Port pin 7",
        "Synthetic:Port pin 9",
    }
    for finding in findings:
        pin_number = finding.subject.rsplit(" ", maxsplit=1)[1]
        assert finding.evidence[f"J1.{pin_number}"] == ("PORT_NORTH",)
        assert finding.evidence[f"J4.{pin_number}"] == ("PORT_WEST",)
        assert finding.mode == "review"
        assert finding.disposition == "OPEN"

    ci = check_ci_with_synthetic_connector_evidence(
        synthetic_project,
        "native-lint-db9-peer-return-fault",
        scenario="four-port-db9-peer-return-fault",
    )
    assert ci.status == "FAIL"
    summary = read_model(
        synthetic_project / "build/native-lint-db9-peer-return-fault/controller/summary.json",
        ValidationSummary,
    )
    assert summary.checks["design_lint"].status == "FAIL"
    report = read_model(
        synthetic_project / "build/native-lint-db9-peer-return-fault/controller/design-lint.json",
        DesignLintReport,
    )
    assert report.connector_coverage is not None
    assert report.connector_coverage.status == "UNDECLARED"
    assert {item.rule_id for item in report.findings} == {PEER_RETURN_RULE_ID}


@pytest.mark.design_lint_rule(rule_id=PEER_RETURN_RULE_ID)
def test_generic_db9_common_peer_return_control_stays_quiet_in_verify_and_ci(
    synthetic_project: Path,
) -> None:
    clear_connectivity_expectations(
        synthetic_project,
        design_lint=connector_lint_policy(),
    )

    result = verify_with_synthetic_connector_evidence(
        synthetic_project,
        scenario="four-port-db9-peer-return-control",
    )

    assert result.status == "FAIL", result.error
    assert result.design_lint is not None
    assert result.design_lint.connector_coverage is not None
    assert result.design_lint.connector_coverage.status == "UNDECLARED"
    assert not any(item.rule_id == PEER_RETURN_RULE_ID for item in result.design_lint.findings)

    ci = check_ci_with_synthetic_connector_evidence(
        synthetic_project,
        "native-lint-db9-peer-return-control",
        scenario="four-port-db9-peer-return-control",
    )
    assert ci.status == "FAIL"
    summary = read_model(
        synthetic_project / "build/native-lint-db9-peer-return-control/controller/summary.json",
        ValidationSummary,
    )
    assert summary.checks["design_lint"].status == "FAIL"
    report = read_model(
        synthetic_project / "build/native-lint-db9-peer-return-control/controller/design-lint.json",
        DesignLintReport,
    )
    assert report.connector_coverage is not None
    assert report.connector_coverage.status == "UNDECLARED"
    assert not any(item.rule_id == PEER_RETURN_RULE_ID for item in report.findings)


def test_exact_ignores_do_not_clear_unreviewed_connector_coverage(
    synthetic_project: Path,
) -> None:
    initial = verify_with_synthetic_connector_evidence(synthetic_project)
    assert initial.design_lint is not None
    contract_path = synthetic_project / "examples/projects/controller/tests/contract.json"
    contract = read_model(contract_path, ProjectTestContract)
    write_model(
        contract_path,
        contract.model_copy(
            update={
                "design_lint": connector_lint_policy(
                    ignores=tuple(
                        DesignLintIgnore(
                            rule_id=item.rule_id,
                            fingerprint=item.fingerprint,
                            reason="Synthetic reviewed pinout accepts this exact observation",
                        )
                        for item in initial.design_lint.findings
                    )
                )
            }
        ),
    )

    reviewed = verify_with_synthetic_connector_evidence(synthetic_project)

    assert reviewed.status == "FAIL", reviewed.error
    assert reviewed.design_lint is not None
    assert reviewed.design_lint.status == "REVIEW"
    assert reviewed.design_lint.connector_coverage is not None
    assert reviewed.design_lint.connector_coverage.status == "UNDECLARED"


def test_reviewed_connector_inventory_clears_verify_and_ci_gate(synthetic_project: Path) -> None:
    initial = verify_with_synthetic_connector_evidence(synthetic_project)
    assert initial.design_lint is not None
    contract_path = synthetic_project / "examples/projects/controller/tests/contract.json"
    contract = read_model(contract_path, ProjectTestContract)
    write_model(
        contract_path,
        contract.model_copy(
            update={
                "design_lint": connector_lint_policy(
                    ignores=tuple(
                        DesignLintIgnore(
                            rule_id=item.rule_id,
                            fingerprint=item.fingerprint,
                            reason="Synthetic reviewed pinout accepts this exact observation",
                        )
                        for item in initial.design_lint.findings
                    )
                )
            }
        ),
    )

    manifest_path = synthetic_project / "examples/projects/controller/project.json"
    manifest = read_model(manifest_path, ProjectManifest)
    write_model(
        manifest_path,
        manifest.model_copy(
            update={
                "connector_reviews": tuple(
                    ConnectorInterfaceReview(
                        reference=reference,
                        disposition="not_applicable",
                        basis="Synthetic fixture does not define external connector requirements",
                    )
                    for reference in ("J1", "J2")
                ),
                "connector_inventory_review": ConnectorInventoryReview(
                    basis="Synthetic review covered every connector in the schematic"
                ),
            }
        ),
    )

    accepted = verify_with_synthetic_connector_evidence(synthetic_project)

    assert accepted.status == "PASS", accepted.error
    assert accepted.design_lint is not None
    assert accepted.design_lint.status == "PASS"
    assert accepted.design_lint.connector_coverage is not None
    assert (
        accepted.design_lint.connector_coverage.inventory_review_basis
        == "Synthetic review covered every connector in the schematic"
    )

    ci_reviewed = check_ci_with_synthetic_connector_evidence(
        synthetic_project, "native-lint-reviewed"
    )
    assert ci_reviewed.status == "PASS"
