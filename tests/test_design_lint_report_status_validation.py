"""Aggregate report status must not understate visible open findings."""

from __future__ import annotations

import ast
from typing import Literal

import pytest
from pydantic import ValidationError

from kicad_tooling.hwrepo.control_input_models import ControlInputBiasHeuristicCoverage
from kicad_tooling.hwrepo.design_lint_finding_identity import finding_fingerprint
from kicad_tooling.hwrepo.design_lint_finding_models import DesignLintFinding, DesignLintIgnore
from kicad_tooling.hwrepo.design_lint_report_models import DesignLintReport
from kicad_tooling.hwrepo.design_lint_report_status_models import (
    CoachProjectIdentityMismatchEvidence,
    ProjectInspectionAbortEvidence,
    ReportStatusBasis,
    ReportStatusCause,
    ReportStatusIssueGroup,
    project_report_status_issues,
)
from kicad_tooling.hwrepo.design_lint_report_status_policy import (
    ReportStatusFacts,
    resolve_report_status_facts,
)
from kicad_tooling.hwrepo.i2c_address_models import I2cAddressCoverageReport
from kicad_tooling.hwrepo.i2c_pullup_models import I2cPullupHeuristicCoverage
from tests.design_lint_report_status_support import EMPTY_STATUS_BASIS as _EMPTY_STATUS_BASIS
from tests.design_lint_report_status_support import POLICY_OWNER

pytestmark = [pytest.mark.design_lint, pytest.mark.architecture]


def _finding(
    *,
    fingerprint: str | None = None,
    subject: str = "J1.1 / J2.1",
    mode: Literal["review", "block", "off"] = "review",
    disposition: Literal["OPEN", "IGNORED", "RULE_OFF"] = "OPEN",
    reason: str | None = None,
) -> DesignLintFinding:
    evidence = {"pins": ("J1.1", "J2.1")}
    return DesignLintFinding(
        rule_id="connector.repeated_pin_function",
        fingerprint=fingerprint
        or finding_fingerprint(
            rule_id="connector.repeated_pin_function",
            subject=subject,
            evidence=evidence,
        ),
        subject=subject,
        message="Repeated connector pins need review",
        evidence=evidence,
        mode=mode,
        disposition=disposition,
        reason=reason,
    )


def _report(
    status: Literal["PASS", "REVIEW", "FAIL", "BLOCKED"],
    *findings: DesignLintFinding,
) -> DesignLintReport:
    return DesignLintReport(status=status, project_id="synthetic-board", findings=findings)


def _v13_report(
    status: Literal["PASS", "REVIEW", "FAIL", "BLOCKED"],
    *,
    project_id: str = "synthetic-board",
    findings: tuple[DesignLintFinding, ...] = (),
    stale_ignores: tuple[DesignLintIgnore, ...] = (),
    status_basis: ReportStatusBasis | None = _EMPTY_STATUS_BASIS,
    issues: tuple[str, ...] = (),
    i2c_address_coverage: I2cAddressCoverageReport | None = None,
    control_input_bias_coverage: ControlInputBiasHeuristicCoverage | None = None,
    i2c_pullup_heuristic_coverage: I2cPullupHeuristicCoverage | None = None,
) -> DesignLintReport:
    return DesignLintReport(
        schema_version="13",
        status=status,
        project_id=project_id,
        findings=findings,
        stale_ignores=stale_ignores,
        status_basis=status_basis,
        issues=issues,
        i2c_address_coverage=i2c_address_coverage or I2cAddressCoverageReport(),
        control_input_bias_coverage=(
            ControlInputBiasHeuristicCoverage()
            if control_input_bias_coverage is None
            else control_input_bias_coverage
        ),
        i2c_pullup_heuristic_coverage=(
            I2cPullupHeuristicCoverage()
            if i2c_pullup_heuristic_coverage is None
            else i2c_pullup_heuristic_coverage
        ),
    )


@pytest.mark.parametrize(
    ("status", "finding"),
    (
        ("PASS", _finding()),
        ("PASS", _finding(mode="block")),
        ("REVIEW", _finding(mode="block")),
        ("FAIL", _finding()),
    ),
)
def test_report_rejects_status_that_disagrees_with_open_findings(
    status: Literal["PASS", "REVIEW", "FAIL", "BLOCKED"],
    finding: DesignLintFinding,
) -> None:
    with pytest.raises(ValidationError, match="open findings|open blocking|require an open"):
        _report(status, finding)


def test_report_accepts_statuses_that_match_open_finding_disposition() -> None:
    review_report = _report("REVIEW", _finding())
    fail_report = _report("FAIL", _finding(mode="block"))
    blocked_report = _report("BLOCKED", _finding(mode="block"))
    pass_report = _report(
        "PASS",
        _finding(disposition="IGNORED", reason="Reviewed against the project interface map."),
    )

    assert review_report.status == "REVIEW"
    assert fail_report.status == "FAIL"
    assert blocked_report.status == "BLOCKED"
    assert pass_report.status == "PASS"


def test_v13_report_restores_typed_status_causes_without_parsing_issue_text() -> None:
    projection = project_report_status_issues(
        (
            ReportStatusIssueGroup(
                messages=("coach project identity mismatch",),
                cause_code="coach_project_identity_mismatch",
                coach_project_identity_mismatch=CoachProjectIdentityMismatchEvidence(
                    requested_project_id="synthetic-board",
                    observed_project_id="other-project",
                ),
            ),
            ReportStatusIssueGroup(messages=("additional detail",)),
        )
    )
    report = _v13_report(
        "BLOCKED",
        status_basis=projection.basis,
        issues=projection.issues,
    )

    restored = DesignLintReport.model_validate_json(report.model_dump_json())

    assert restored.schema_version == "13"
    assert restored.status_basis == projection.basis
    assert restored.issues == ("coach project identity mismatch", "additional detail")
    assert restored.status_basis is not None
    assert restored.status_basis.causes[0].issue_indexes == (0,)
    assert restored.status_basis.causes[0].coach_project_identity_mismatch == (
        CoachProjectIdentityMismatchEvidence(
            requested_project_id="synthetic-board",
            observed_project_id="other-project",
        )
    )


def test_coach_project_mismatch_requires_ids_bound_to_report_project() -> None:
    evidence = CoachProjectIdentityMismatchEvidence(
        requested_project_id="synthetic-board",
        observed_project_id="other-project",
    )
    with pytest.raises(ValueError, match="requires typed project IDs"):
        project_report_status_issues(
            (
                ReportStatusIssueGroup(
                    messages=("coach project identity mismatch",),
                    cause_code="coach_project_identity_mismatch",
                ),
            )
        )
    with pytest.raises(ValidationError, match="must name different projects"):
        CoachProjectIdentityMismatchEvidence(
            requested_project_id="synthetic-board",
            observed_project_id="synthetic-board",
        )
    with pytest.raises(ValidationError, match="requires its matching status cause"):
        ReportStatusCause(
            code="peer_context_binding",
            issue_indexes=(0,),
            coach_project_identity_mismatch=evidence,
        )

    projection = project_report_status_issues(
        (
            ReportStatusIssueGroup(
                messages=("coach project identity mismatch",),
                cause_code="coach_project_identity_mismatch",
                coach_project_identity_mismatch=evidence,
            ),
        )
    )
    with pytest.raises(ValidationError, match="must match the report project"):
        _v13_report(
            "BLOCKED",
            project_id="different-report-project",
            status_basis=projection.basis,
            issues=projection.issues,
        )


def test_project_inspection_abort_requires_bounded_context_at_projection_boundary() -> None:
    abort = ProjectInspectionAbortEvidence(
        stage="source_freshness_validation",
        exception_kind="ValueError",
    )
    projection = project_report_status_issues(
        (
            ReportStatusIssueGroup(
                messages=("source changed during inspection",),
                cause_code="project_inspection_aborted",
                project_inspection_abort=abort,
            ),
        )
    )

    cause = projection.basis.causes[0]
    assert cause.code == "project_inspection_aborted"
    assert cause.issue_indexes == (0,)
    assert cause.project_inspection_abort == abort

    with pytest.raises(ValueError, match="requires typed failure context"):
        project_report_status_issues(
            (
                ReportStatusIssueGroup(
                    messages=("source changed during inspection",),
                    cause_code="project_inspection_aborted",
                ),
            )
        )
    with pytest.raises(ValidationError, match="requires its matching status cause"):
        ReportStatusCause(
            code="peer_context_binding",
            issue_indexes=(0,),
            project_inspection_abort=abort,
        )


def test_legacy_v13_pcb_drc_status_cause_remains_readable_but_new_projection_is_typed() -> None:
    legacy_basis = ReportStatusBasis(
        causes=(ReportStatusCause(code="pcb_drc_candidate_source_binding", issue_indexes=(0,)),)
    )
    report = _v13_report(
        "BLOCKED",
        status_basis=legacy_basis,
        issues=("PCB DRC source binding failed",),
    )

    assert report.status_basis == legacy_basis
    with pytest.raises(ValueError, match="requires typed identity and candidate evidence"):
        project_report_status_issues(
            (
                ReportStatusIssueGroup(
                    messages=("PCB DRC source binding failed",),
                    cause_code="pcb_drc_candidate_source_binding",
                ),
            )
        )


def test_v13_report_requires_a_typed_basis_and_consistent_aggregate_status() -> None:
    with pytest.raises(ValidationError, match="requires a typed status basis"):
        _v13_report("BLOCKED", status_basis=None)

    basis = ReportStatusBasis(
        causes=(
            ReportStatusCause(
                code="project_inspection_aborted",
                issue_indexes=(0,),
            ),
        )
    )
    with pytest.raises(ValidationError, match="disagrees with typed evidence"):
        _v13_report("PASS", status_basis=basis, issues=("inspection failed",))


def test_v13_status_uses_serialized_coverage_and_open_finding_evidence() -> None:
    blocked_coverage = I2cAddressCoverageReport(
        status="BLOCKED", issue="Source-bound netlist evidence is unavailable"
    )
    blocked = _v13_report("BLOCKED", i2c_address_coverage=blocked_coverage)
    with pytest.raises(ValidationError, match="disagrees with typed evidence"):
        _v13_report("PASS", i2c_address_coverage=blocked_coverage)

    review = _v13_report("REVIEW", findings=(_finding(),))
    fail = _v13_report("FAIL", findings=(_finding(mode="block"),))
    assert blocked.status == "BLOCKED"
    assert review.status == "REVIEW"
    assert fail.status == "FAIL"


def test_v13_ignored_and_rule_off_findings_remain_visible_without_review_status() -> None:
    ignored = _finding(disposition="IGNORED", reason="Reviewed against the project contract")
    rule_off = _finding(
        subject="J1.2 / J2.2",
        mode="off",
        disposition="RULE_OFF",
        reason="The project reviewed this rule and disabled it",
    )

    report = _v13_report("PASS", findings=(ignored, rule_off))

    assert report.status == "PASS"
    assert report.findings == (ignored, rule_off)
    assert report.build_authorized is False


def test_v13_stale_ignore_requires_review_even_without_current_findings() -> None:
    stale_ignore = DesignLintIgnore(
        rule_id="connector.repeated_pin_function",
        fingerprint="b" * 64,
        reason="This exact finding was reviewed in an earlier source revision",
    )

    report = _v13_report("REVIEW", stale_ignores=(stale_ignore,))

    assert report.status == "REVIEW"
    assert report.findings == ()
    assert report.stale_ignores == (stale_ignore,)


def test_v13_native_validation_failure_is_separate_from_lint_status() -> None:
    report = DesignLintReport(
        schema_version="13",
        status="PASS",
        project_id="synthetic-board",
        native_summary="build/native/controller/summary.json",
        native_status="FAIL",
        status_basis=_EMPTY_STATUS_BASIS,
    )

    restored = DesignLintReport.model_validate_json(report.model_dump_json())

    assert restored.status == "PASS"
    assert restored.native_status == "FAIL"
    assert restored.build_authorized is False


@pytest.mark.parametrize(
    ("control_input_bias_coverage", "i2c_pullup_heuristic_coverage"),
    (
        (
            ControlInputBiasHeuristicCoverage(
                status="BLOCKED", issue="Control-input source identity is stale"
            ),
            None,
        ),
        (
            None,
            I2cPullupHeuristicCoverage(
                status="BLOCKED", issue="I2C pull-up source identity is stale"
            ),
        ),
    ),
)
def test_v13_restoration_uses_blocked_heuristic_coverage_without_a_cause(
    control_input_bias_coverage: ControlInputBiasHeuristicCoverage | None,
    i2c_pullup_heuristic_coverage: I2cPullupHeuristicCoverage | None,
) -> None:
    blocked = _v13_report(
        "BLOCKED",
        control_input_bias_coverage=control_input_bias_coverage,
        i2c_pullup_heuristic_coverage=i2c_pullup_heuristic_coverage,
    )

    with pytest.raises(ValidationError, match="disagrees with typed evidence"):
        _v13_report(
            "PASS",
            control_input_bias_coverage=control_input_bias_coverage,
            i2c_pullup_heuristic_coverage=i2c_pullup_heuristic_coverage,
        )

    restored = DesignLintReport.model_validate_json(blocked.model_dump_json())
    assert restored.status == "BLOCKED"
    assert restored.status_basis == _EMPTY_STATUS_BASIS


@pytest.mark.parametrize(
    ("facts", "expected"),
    (
        (ReportStatusFacts(False, False, False), "PASS"),
        (ReportStatusFacts(False, False, True), "REVIEW"),
        (ReportStatusFacts(False, True, True), "FAIL"),
        (ReportStatusFacts(True, False, True), "BLOCKED"),
        (ReportStatusFacts(True, True, True), "BLOCKED"),
    ),
)
def test_shared_status_policy_applies_one_precedence_order(
    facts: ReportStatusFacts,
    expected: Literal["PASS", "REVIEW", "FAIL", "BLOCKED"],
) -> None:
    assert resolve_report_status_facts(facts) == expected


def test_shared_status_policy_is_independent_of_evaluator_types() -> None:
    assert len(POLICY_OWNER.read_text(encoding="utf-8").splitlines()) < 500
    tree = ast.parse(POLICY_OWNER.read_text(encoding="utf-8"), filename=POLICY_OWNER.as_posix())
    imported_modules = {
        alias.name
        for node in ast.walk(tree)
        if isinstance(node, ast.Import)
        for alias in node.names
    }
    imported_modules.update(
        node.module or "" for node in ast.walk(tree) if isinstance(node, ast.ImportFrom)
    )
    assert not any("design_lint_evaluation_types" in name for name in imported_modules)
