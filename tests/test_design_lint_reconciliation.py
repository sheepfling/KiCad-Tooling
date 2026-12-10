"""Source-bound finding comparisons keep accepted and removed evidence visible."""

from __future__ import annotations

from pathlib import Path
from typing import Literal, get_args

import pytest

from kicad_tooling.hwrepo.design_lint_finding_identity import finding_fingerprint
from kicad_tooling.hwrepo.design_lint_finding_models import DesignLintRuleOverride
from kicad_tooling.hwrepo.design_lint_reconciliation import (
    MAX_BASELINE_REPORT_BYTES,
    SEPARATELY_COMPARED_REPORT_FIELDS,
    parse_baseline_design_lint_report,
    reconcile_design_lint_reports,
)
from kicad_tooling.hwrepo.design_lint_reconciliation_models import (
    DesignLintReportEvidenceField,
)
from kicad_tooling.hwrepo.design_lint_reconciliation_text import reconciliation_text
from kicad_tooling.hwrepo.design_lint_report_models import DesignLintReport
from kicad_tooling.hwrepo.design_lint_rule_types import DesignLintRuleId
from kicad_tooling.hwrepo.mcp_workflow import reconcile_design_lint as reconcile_design_lint_mcp
from kicad_tooling.hwrepo.models import DesignLintFinding
from kicad_tooling.hwrepo.pcb_component_inventory_models import (
    PcbComponentInventoryCoverageReport,
)
from tests.design_lint_reconciliation_support import reconciliation_report

pytestmark = pytest.mark.design_lint


def test_reconciliation_field_type_covers_every_report_field_not_compared_separately() -> None:
    assert set(get_args(DesignLintReportEvidenceField)) == (
        set(DesignLintReport.model_fields) - SEPARATELY_COMPARED_REPORT_FIELDS
    )


def test_oversized_baseline_is_rejected_before_report_validation_or_native_inspection() -> None:
    payload = " " * (MAX_BASELINE_REPORT_BYTES + 1)

    with pytest.raises(ValueError, match="exceeds the 10 MiB input limit"):
        parse_baseline_design_lint_report(payload)
    with pytest.raises(ValueError, match="exceeds the 10 MiB input limit"):
        reconcile_design_lint_mcp(
            Path("/missing-project"),
            "missing-project",
            "missing-summary.json",
            payload,
        )


def _finding(
    identity_seed: str,
    *,
    rule_id: DesignLintRuleId = "connector.repeated_pin_function",
    disposition: Literal["OPEN", "IGNORED", "RULE_OFF"] = "OPEN",
    reason: str | None = None,
    message: str = "Repeated connector pin functions use different nets",
) -> DesignLintFinding:
    subject = f"J1.7 / J2.7 [{identity_seed}]"
    evidence = {"pins": ("J1.7", "J2.7"), "nets": ("RETURN_A", "RETURN_B")}
    return DesignLintFinding(
        rule_id=rule_id,
        fingerprint=finding_fingerprint(
            rule_id=rule_id,
            subject=subject,
            evidence=evidence,
        ),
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
    rule_overrides: tuple[DesignLintRuleOverride, ...] = (),
) -> DesignLintReport:
    return reconciliation_report(
        findings=findings,
        source_sha256=source_sha256,
        netlist_sha256=netlist_sha256,
        project_id=project_id,
        catalog=catalog,
        status=status,
        rule_overrides=rule_overrides,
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
    off_reason = "Rule intentionally disabled for this project"
    added = _finding(
        "4" * 64,
        rule_id="component.peer_power_output_unconnected",
        disposition="RULE_OFF",
        reason=off_reason,
    )
    baseline = _report(findings=(removed, persistent, reclassified_before))
    current = _report(
        findings=(reclassified_after, added, persistent),
        source_sha256="c" * 64,
        rule_overrides=(
            DesignLintRuleOverride(
                rule_id=added.rule_id,
                mode="off",
                reason=off_reason,
            ),
        ),
    )

    report = reconcile_design_lint_reports(baseline, current)

    assert report.status == "REVIEW"
    assert report.changed_source_paths == ("schematic.kicad_sch",)
    assert {item.kind for item in report.transitions} == {
        "PERSISTING",
        "NO_LONGER_REPORTED",
        "RECLASSIFIED",
        "NEW",
    }
    expected_order = {
        persistent.fingerprint: "PERSISTING",
        removed.fingerprint: "NO_LONGER_REPORTED",
        reclassified_before.fingerprint: "RECLASSIFIED",
        added.fingerprint: "NEW",
    }
    assert tuple(item.kind for item in report.transitions) == tuple(
        expected_order[fingerprint] for fingerprint in sorted(expected_order)
    )
    transitions = {item.kind: item for item in report.transitions}
    assert transitions["PERSISTING"].current == persistent
    assert transitions["RECLASSIFIED"].baseline == reclassified_before
    assert transitions["RECLASSIFIED"].current == reclassified_after
    assert transitions["NEW"].current == added
    assert transitions["NO_LONGER_REPORTED"].baseline == removed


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
    baseline = _report(findings=(duplicate, duplicate))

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
    evidence_change = next(
        change for change in result.evidence_changes if change.report_field == field
    )
    assert evidence_change.baseline_sha256 != evidence_change.current_sha256
    assert (
        f"Evidence field {field} SHA-256: {evidence_change.baseline_sha256} -> "
        f"{evidence_change.current_sha256}" in reconciliation_text(result)
    )


def test_other_report_context_changes_are_not_silently_unchanged() -> None:
    baseline = _report(status="PASS")
    current = DesignLintReport.model_validate(
        {**baseline.model_dump(), "next_actions": ("Review updated evidence",)}
    )
    result = reconcile_design_lint_reports(baseline, current)

    assert result.status == "REVIEW"
    assert any("next_actions" in change for change in result.context_changes)


def test_per_run_pcb_geometry_path_does_not_change_semantic_reconciliation() -> None:
    inventory = PcbComponentInventoryCoverageReport(
        status="COMPLETE",
        mode="review",
        netlist_sha256="b" * 64,
        board_path="projects/controller/kicad/controller.kicad_pcb",
        board_sha256="c" * 64,
        snapshot_path="build/design-lint/pcb-geometry-aaaaaaaaaaaa/snapshot.json",
        snapshot_sha256="d" * 64,
        snapshot_schema="15",
        kicad_version="10.0.5",
        image="ghcr.io/kicad/kicad:10.0.5@sha256:" + "e" * 64,
        probe_sha256="f" * 64,
    )
    baseline = _report(status="PASS").model_copy(update={"pcb_component_inventory": inventory})
    current = baseline.model_copy(
        update={
            "pcb_component_inventory": inventory.model_copy(
                update={
                    "snapshot_path": "build/design-lint/pcb-geometry-bbbbbbbbbbbb/snapshot.json"
                }
            )
        }
    )

    report = reconcile_design_lint_reports(baseline, current)

    assert report.status == "UNCHANGED"
    assert report.context_changes == ()
    assert report.evidence_changes == ()

    changed_snapshot = current.model_copy(
        update={
            "pcb_component_inventory": inventory.model_copy(
                update={
                    "snapshot_path": "build/design-lint/pcb-geometry-bbbbbbbbbbbb/snapshot.json",
                    "snapshot_sha256": "a" * 64,
                }
            )
        }
    )
    changed_report = reconcile_design_lint_reports(baseline, changed_snapshot)

    assert changed_report.status == "REVIEW"
    assert any("pcb_component_inventory" in item for item in changed_report.context_changes)
    inventory_change = next(
        item
        for item in changed_report.evidence_changes
        if item.report_field == "pcb_component_inventory"
    )
    assert inventory_change.baseline_sha256 != inventory_change.current_sha256


def test_legacy_reconciliation_schema_restores_without_typed_evidence_changes() -> None:
    current = reconcile_design_lint_reports(_report(status="PASS"), _report(status="PASS"))
    legacy_payload = current.model_dump(mode="python")
    legacy_payload["schema_version"] = "3"
    legacy_payload.pop("evidence_changes")

    restored = type(current).model_validate(legacy_payload)

    assert restored.schema_version == "3"
    assert restored.evidence_changes == ()
