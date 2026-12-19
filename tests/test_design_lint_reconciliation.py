"""Source-bound finding comparisons keep accepted and removed evidence visible."""

from __future__ import annotations

from typing import Literal

import pytest

from kicad_tooling.hwrepo.design_lint import rule_catalog
from kicad_tooling.hwrepo.design_lint_connectivity_snapshot_models import (
    DesignLintConnectivitySnapshot,
    NetlistPinConnectivityState,
)
from kicad_tooling.hwrepo.design_lint_fingerprint import design_lint_fingerprint
from kicad_tooling.hwrepo.design_lint_reconciliation import reconcile_design_lint_reports
from kicad_tooling.hwrepo.design_lint_reconciliation_models import DesignLintReconciliationReport
from kicad_tooling.hwrepo.design_lint_reconciliation_text import reconciliation_text
from kicad_tooling.hwrepo.design_lint_report_models import DesignLintReport
from kicad_tooling.hwrepo.models import DesignLintFinding, DesignLintIgnore, DesignLintRuleOverride

pytestmark = [pytest.mark.design_lint, pytest.mark.evidence_lint]


@pytest.mark.parametrize("side", ("baseline", "current"))
def test_saved_reconciliation_requires_complete_finding_transitions(side: str) -> None:
    finding = _finding("1" * 64)
    report = reconcile_design_lint_reports(
        _report(findings=(finding,)), _report(findings=(finding,))
    )
    data = report.model_dump()
    data[f"{side}_findings"] = ()
    with pytest.raises(ValueError, match=f"retain all {side} findings"):
        DesignLintReconciliationReport.model_validate(data)


def test_saved_reconciliation_rejects_duplicate_transitions() -> None:
    finding = _finding("1" * 64)
    report = reconcile_design_lint_reports(
        _report(findings=(finding,)), _report(findings=(finding,))
    )
    data = report.model_dump()
    data["transitions"] *= 2
    with pytest.raises(ValueError, match="retain all baseline findings|unique fingerprints"):
        DesignLintReconciliationReport.model_validate(data)


@pytest.mark.parametrize("paths", ((), ("other.kicad_sch",), ("schematic.kicad_sch",) * 2))
def test_saved_reconciliation_requires_exact_changed_source_paths(paths: tuple[str, ...]) -> None:
    report = reconcile_design_lint_reports(_report(), _report(source_sha256="c" * 64))
    data = report.model_dump()
    data["changed_source_paths"] = paths
    with pytest.raises(ValueError, match="Changed source paths"):
        DesignLintReconciliationReport.model_validate(data)


@pytest.mark.parametrize("field", ("policy_path", "policy_sha256"))
def test_saved_reconciliation_requires_paired_policy_evidence(field: str) -> None:
    report = reconcile_design_lint_reports(_report(), _report())
    data = report.model_dump()
    data[f"baseline_{field}"] = "policy.json" if field == "policy_path" else "d" * 64
    with pytest.raises(ValueError, match="policy path and digest"):
        DesignLintReconciliationReport.model_validate(data)


@pytest.mark.parametrize("field", ("policy_path", "policy_sha256"))
def test_saved_lint_requires_paired_policy_evidence(field: str) -> None:
    data = _report().model_dump()
    data[field] = "policy.json" if field == "policy_path" else "d" * 64
    with pytest.raises(ValueError, match="policy path and digest"):
        DesignLintReport.model_validate(data)


def test_saved_reconciliation_cannot_claim_unchanged_for_open_findings() -> None:
    report = reconcile_design_lint_reports(
        _report(findings=(_finding("1" * 64),)), _report(findings=(_finding("1" * 64),))
    )
    data = report.model_dump()
    data["status"] = "UNCHANGED"
    data["context_changes"] = ()
    with pytest.raises(ValueError, match="passing current report without open findings"):
        DesignLintReconciliationReport.model_validate(data)


def _finding(
    fingerprint: str,
    *,
    disposition: Literal["OPEN", "IGNORED", "RULE_OFF"] = "OPEN",
    reason: str | None = None,
    message: str = "Repeated connector pin functions use different nets",
) -> DesignLintFinding:
    subject = "J1.7 / J2.7"
    evidence = {"pins": ("J1.7", "J2.7"), "nets": ("RETURN_A", "RETURN_B"), "case": (fingerprint,)}
    return DesignLintFinding(
        rule_id="connector.repeated_pin_function",
        fingerprint=design_lint_fingerprint("connector.repeated_pin_function", subject, evidence),
        subject=subject,
        message=message,
        evidence=evidence,
        mode="review" if disposition != "RULE_OFF" else "off",
        disposition=disposition,
        reason=reason,
    )


def _report(
    *,
    findings: tuple[DesignLintFinding, ...] = (),
    source_sha256: str = "a" * 64,
    netlist_sha256: str | None = "b" * 64,
    project_id: str = "synthetic-board",
    catalog: bool = True,
    status: Literal["PASS", "REVIEW", "FAIL", "BLOCKED"] = "REVIEW",
) -> DesignLintReport:
    sources = {"schematic.kicad_sch": source_sha256} if source_sha256 else {}
    snapshot = (
        DesignLintConnectivitySnapshot(
            project_id=project_id,
            source_hashes=sources,
            netlist_sha256=netlist_sha256,
            kicad_version="10.0.5",
            toolchain_image="registry.example/kicad@sha256:" + "c" * 64,
            coverage="COMPLETE",
            pin_states={
                "J1.7": NetlistPinConnectivityState(net="RETURN_A", peers=("J2.7",)),
                "J2.7": NetlistPinConnectivityState(net="RETURN_A", peers=("J1.7",)),
            },
        )
        if sources and netlist_sha256 is not None
        else None
    )
    return DesignLintReport(
        status=status,
        project_id=project_id,
        source_hashes=sources,
        netlist_sha256=netlist_sha256,
        connectivity_snapshot=snapshot,
        rule_catalog=rule_catalog() if catalog else None,
        findings=findings,
        rule_overrides=tuple(
            DesignLintRuleOverride(rule_id=item.rule_id, mode="off", reason=item.reason)
            for item in findings
            if item.disposition == "RULE_OFF" and item.reason is not None
        ),
        policy_ignores=tuple(
            DesignLintIgnore(rule_id=item.rule_id, fingerprint=item.fingerprint, reason=item.reason)
            for item in findings
            if item.disposition == "IGNORED" and item.reason is not None
        ),
    )


def test_reconciliation_preserves_persistent_new_removed_and_reclassified_findings() -> None:
    persistent = _finding(
        "1" * 64,
        disposition="IGNORED",
        reason="Interface map documents isolation",
    )
    removed = _finding("2" * 64)
    reclassified_before = _finding("3" * 64)
    reclassified_after = _finding(
        "3" * 64,
        disposition="IGNORED",
        reason="Reviewed harness-only return",
    )
    added = _finding(
        "4" * 64,
        disposition="RULE_OFF",
        reason="Rule intentionally disabled for this project",
    )
    added = added.model_copy(
        update={
            "rule_id": "connector.peer_pin_assignment_outlier",
            "fingerprint": design_lint_fingerprint(
                "connector.peer_pin_assignment_outlier", added.subject, added.evidence
            ),
        }
    )
    baseline = _report(findings=(removed, persistent, reclassified_before))
    current = _report(
        findings=(reclassified_after, added, persistent),
        source_sha256="c" * 64,
    )

    report = reconcile_design_lint_reports(baseline, current)

    assert report.status == "REVIEW"
    assert report.changed_source_paths == ("schematic.kicad_sch",)
    transitions = {item.fingerprint: item for item in report.transitions}
    assert transitions[persistent.fingerprint].kind == "PERSISTING"
    assert transitions[persistent.fingerprint].current == persistent
    assert transitions[reclassified_before.fingerprint].kind == "RECLASSIFIED"
    assert transitions[reclassified_before.fingerprint].baseline == reclassified_before
    assert transitions[reclassified_before.fingerprint].current == reclassified_after
    assert transitions[added.fingerprint].kind == "NEW"
    assert transitions[added.fingerprint].current == added
    assert transitions[removed.fingerprint].kind == "NO_LONGER_REPORTED"
    assert transitions[removed.fingerprint].baseline == removed


def test_unchanged_report_keeps_ignored_finding_visible() -> None:
    ignored = _finding("5" * 64, disposition="IGNORED", reason="Reviewed exact return topology")
    prior = _report(findings=(ignored,), status="PASS")

    report = reconcile_design_lint_reports(prior, prior)

    assert report.status == "UNCHANGED"
    assert len(report.transitions) == 1
    assert report.transitions[0].kind == "PERSISTING"
    assert report.transitions[0].current == ignored
    assert report.transitions[0].current is not None
    assert report.transitions[0].current.disposition == "IGNORED"
    assert report.transitions[0].current.reason == "Reviewed exact return topology"


def test_unchanged_open_finding_still_requires_review() -> None:
    finding = _finding("7" * 64)
    prior = _report(findings=(finding,), status="REVIEW")

    report = reconcile_design_lint_reports(prior, prior)

    assert report.status == "REVIEW"
    assert report.transitions[0].kind == "PERSISTING"
    assert report.current_findings == (finding,)
    assert any("does not accept" in item for item in report.context_changes)


@pytest.mark.parametrize(
    ("baseline", "current", "issue_fragment"),
    (
        (_report(source_sha256=""), _report(), "Baseline report has no source hashes"),
        (_report(netlist_sha256=None), _report(), "Baseline report has no native netlist hash"),
        (_report(catalog=False), _report(), "Baseline report has no rule catalog digest"),
        (
            _report(project_id="board-a"),
            _report(project_id="board-b"),
            "different project IDs",
        ),
    ),
)
def test_unbound_or_cross_project_comparison_blocks(
    baseline: DesignLintReport,
    current: DesignLintReport,
    issue_fragment: str,
) -> None:
    report = reconcile_design_lint_reports(baseline, current)

    assert report.status == "BLOCKED"
    assert report.issue is not None
    assert issue_fragment in report.issue


def test_duplicate_fingerprints_block_without_guessing_a_match() -> None:
    duplicate = _finding("6" * 64)
    with pytest.raises(ValueError, match="fingerprints must be unique"):
        _report(findings=(duplicate, duplicate))
    baseline = _report(findings=(duplicate,)).model_copy(
        update={"findings": (duplicate, duplicate)}
    )

    report = reconcile_design_lint_reports(baseline, _report())

    assert report.status == "BLOCKED"
    assert report.transitions == ()
    assert report.issue is not None
    assert "repeats finding fingerprints" in report.issue
    assert report.baseline_findings == (duplicate, duplicate)


@pytest.mark.parametrize("invalid_side", ["baseline", "current"])
@pytest.mark.parametrize("failure", ["blocked", "unbound"])
def test_incomplete_or_unbound_report_does_not_invent_finding_transitions(
    invalid_side: str, failure: str
) -> None:
    retained = _finding("6" * 64)
    other = _finding("7" * 64)
    baseline = _report(findings=(retained,))
    current = _report(findings=(other,))
    if invalid_side == "baseline":
        baseline = _report(
            findings=(retained,),
            status="BLOCKED" if failure == "blocked" else "REVIEW",
            netlist_sha256=None if failure == "unbound" else "b" * 64,
        )
    else:
        current = _report(
            findings=(other,),
            status="BLOCKED" if failure == "blocked" else "REVIEW",
            netlist_sha256=None if failure == "unbound" else "b" * 64,
        )

    result = reconcile_design_lint_reports(baseline, current)

    assert result.status == "BLOCKED"
    assert result.transitions == ()
    assert result.baseline_findings == (retained,)
    assert result.current_findings == (other,)
    rendered = reconciliation_text(result)
    assert "comparison unavailable" in rendered
    assert "NO_LONGER_REPORTED" not in rendered
    assert "NEW [" not in rendered
    assert "J1.7 / J2.7" in rendered


def test_blocked_empty_current_findings_do_not_look_resolved() -> None:
    finding = _finding("8" * 64)
    result = reconcile_design_lint_reports(_report(findings=(finding,)), _report(status="BLOCKED"))

    assert result.status == "BLOCKED"
    assert result.transitions == ()
    assert result.baseline_findings == (finding,)
    assert "NO_LONGER_REPORTED" not in reconciliation_text(result)


def test_incompatible_native_snapshots_do_not_classify_finding_changes() -> None:
    finding = _finding("9" * 64)
    baseline = _report(findings=(finding,))
    current = _report()
    assert current.connectivity_snapshot is not None
    current = current.model_copy(
        update={
            "connectivity_snapshot": current.connectivity_snapshot.model_copy(
                update={"kicad_version": "10.0.0"}
            )
        }
    )

    result = reconcile_design_lint_reports(baseline, current)
    assert result.status == "BLOCKED"
    assert result.connectivity_comparison == "INCOMPATIBLE"
    assert result.transitions == ()
    assert result.baseline_findings == (finding,)


def test_text_reconciliation_keeps_dismissed_and_removed_rows_reviewable() -> None:
    ignored = _finding("8" * 64, disposition="IGNORED", reason="Mapped in connector pinout")
    removed = _finding("9" * 64)
    report = reconcile_design_lint_reports(
        _report(findings=(ignored, removed)),
        _report(findings=(ignored,)),
    )

    rendered = reconciliation_text(report)

    assert report.status == "REVIEW"
    assert "PERSISTING" in rendered
    assert "IGNORED [connector.repeated_pin_function]" in rendered
    assert "Mapped in connector pinout" in rendered
    assert "NO_LONGER_REPORTED" in rendered
    assert "J1.7 / J2.7" in rendered


def test_changed_source_requires_review_when_findings_and_connectivity_match() -> None:
    result = reconcile_design_lint_reports(
        _report(status="PASS"), _report(status="PASS", source_sha256="d" * 64)
    )

    assert result.status == "REVIEW"
    assert result.changed_source_paths == ("schematic.kicad_sch",)
    assert result.transitions == ()
    assert result.connectivity_changes == ()
    assert "Declared source changed" in reconciliation_text(result)


def test_changed_native_netlist_requires_review_when_source_and_findings_match() -> None:
    result = reconcile_design_lint_reports(
        _report(status="PASS"), _report(status="PASS", netlist_sha256="e" * 64)
    )

    assert result.status == "REVIEW"
    assert result.changed_source_paths == ()
    assert result.transitions == ()
    assert result.connectivity_changes == ()
    assert "Native netlist digest changed" in reconciliation_text(result)


@pytest.mark.parametrize(
    ("field", "coverage"),
    (
        (
            "control_input_bias_coverage",
            {"status": "PENDING", "source_path": "electrical.json", "source_sha256": "d" * 64},
        ),
        (
            "i2c_pullup_heuristic_coverage",
            {
                "status": "NOT_APPLICABLE",
                "source_path": "electrical.json",
                "source_sha256": "d" * 64,
            },
        ),
        ("pcb_track_width", {"status": "DISABLED", "mode": "off"}),
    ),
)
def test_coverage_change_requires_review_even_when_findings_and_sources_match(
    field: str, coverage: dict[str, str]
) -> None:
    baseline = _report(status="PASS")
    current = DesignLintReport.model_validate({**baseline.model_dump(), field: coverage})
    result = reconcile_design_lint_reports(baseline, current)

    assert result.status == "REVIEW"
    assert result.transitions == ()
    assert result.changed_source_paths == ()
    assert any(field in change for change in result.context_changes)
    assert field in reconciliation_text(result)


def test_other_report_context_changes_are_not_silently_unchanged() -> None:
    baseline = _report(status="PASS")
    current = DesignLintReport.model_validate(
        {**baseline.model_dump(), "next_actions": ("Review updated evidence",)}
    )
    result = reconcile_design_lint_reports(baseline, current)

    assert result.status == "REVIEW"
    assert any("next_actions" in change for change in result.context_changes)
