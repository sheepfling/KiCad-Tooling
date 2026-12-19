"""Compare source-bound design-lint reports without suppressing findings."""

from __future__ import annotations

import hashlib
import json
from collections import Counter
from typing import Literal

from .design_lint_component_identity import (
    compare_component_identities,
    component_identity_keys_are_unique,
)
from .design_lint_component_identity_models import DesignLintComponentIdentityChange
from .design_lint_connectivity_snapshot import (
    compare_connectivity_snapshots,
    compare_pin_metadata_snapshots,
)
from .design_lint_connectivity_snapshot_models import (
    DesignLintConnectivityChange,
    DesignLintConnectivitySnapshot,
    DesignLintPinMetadataChange,
)
from .design_lint_finding_models import DesignLintFinding
from .design_lint_reconciliation_models import (
    DesignLintFindingTransition,
    DesignLintReconciliationReport,
)
from .design_lint_report_models import DesignLintReport

_SEPARATELY_COMPARED_FIELDS = frozenset(
    {
        "project_id",
        "status",
        "source_hashes",
        "netlist_sha256",
        "board_only_evidence",
        "connectivity_snapshot",
        "native_status",
        "native_summary",
        "project_manifest_sha256",
        "policy_path",
        "policy_sha256",
        "findings",
        "rule_overrides",
        "stale_ignores",
        "expired_ignores",
        "expired_rule_overrides",
        "review_date",
        "issues",
    }
)


def _report_sha256(report: DesignLintReport) -> str:
    payload = json.dumps(report.model_dump(mode="json"), sort_keys=True, separators=(",", ":"))
    return hashlib.sha256(payload.encode("utf-8")).hexdigest()


def _connectivity_sha256(snapshot: DesignLintConnectivitySnapshot | None) -> str | None:
    if snapshot is None:
        return None
    payload = json.dumps(snapshot.model_dump(mode="json"), sort_keys=True, separators=(",", ":"))
    return hashlib.sha256(payload.encode("utf-8")).hexdigest()


def _finding_transitions(
    baseline: DesignLintReport,
    current: DesignLintReport,
) -> tuple[DesignLintFindingTransition, ...]:
    before = {item.fingerprint: item for item in baseline.findings}
    after = {item.fingerprint: item for item in current.findings}
    rows: list[DesignLintFindingTransition] = []
    for key in sorted(before.keys() | after.keys()):
        old = before.get(key)
        new = after.get(key)
        if old is None:
            kind: Literal["PERSISTING", "NEW", "NO_LONGER_REPORTED", "RECLASSIFIED"] = "NEW"
        elif new is None:
            kind = "NO_LONGER_REPORTED"
        elif old == new:
            kind = "PERSISTING"
        else:
            kind = "RECLASSIFIED"
        rows.append(
            DesignLintFindingTransition(
                fingerprint=key,
                kind=kind,
                baseline=old,
                current=new,
            )
        )
    return tuple(rows)


def _ordered_findings(report: DesignLintReport) -> tuple[DesignLintFinding, ...]:
    """Retain raw report findings even when duplicate keys prevent safe matching."""
    return tuple(
        sorted(
            report.findings,
            key=lambda item: (
                item.fingerprint,
                item.rule_id,
                item.subject,
                item.disposition,
                item.reason or "",
                json.dumps(item.model_dump(mode="json"), sort_keys=True, separators=(",", ":")),
            ),
        )
    )


def _input_issue(report: DesignLintReport, label: str) -> str | None:
    if report.status == "BLOCKED":
        return f"{label} design-lint report is BLOCKED"
    if not report.source_hashes:
        return f"{label} report has no source hashes"
    if report.netlist_sha256 is None and report.board_only_evidence is None:
        return f"{label} report has no native netlist or board-only evidence"
    if report.rule_catalog is None:
        return f"{label} report has no rule catalog digest"
    duplicates = [
        key
        for key, count in Counter(item.fingerprint for item in report.findings).items()
        if count > 1
    ]
    if duplicates:
        return f"{label} report repeats finding fingerprints: {', '.join(sorted(duplicates))}"
    return None


def reconcile_design_lint_reports(
    baseline: DesignLintReport,
    current: DesignLintReport,
) -> DesignLintReconciliationReport:
    """Classify finding changes while retaining every old and current finding.

    ``NO_LONGER_REPORTED`` records are change evidence, not accepted dismissals.
    Ignored and rule-off findings remain present in both reports and transitions.
    """
    baseline_snapshot = baseline.connectivity_snapshot
    current_snapshot = current.connectivity_snapshot
    connectivity_comparison: Literal["COMPLETE", "PARTIAL", "UNAVAILABLE", "INCOMPATIBLE"]
    connectivity_changes: tuple[DesignLintConnectivityChange, ...] = ()
    pin_metadata_comparison: Literal["COMPLETE", "PARTIAL", "UNAVAILABLE", "INCOMPATIBLE"] = (
        "UNAVAILABLE"
    )
    pin_metadata_changes: tuple[DesignLintPinMetadataChange, ...] = ()
    component_comparison: Literal["COMPLETE", "PARTIAL", "UNAVAILABLE", "INCOMPATIBLE"] = (
        "UNAVAILABLE"
    )
    component_changes: tuple[DesignLintComponentIdentityChange, ...] = ()
    connectivity_issue: str | None = None
    if (
        baseline.status == "BLOCKED"
        or current.status == "BLOCKED"
        or baseline_snapshot is None
        or current_snapshot is None
    ):
        connectivity_comparison = "UNAVAILABLE"
    elif baseline.project_id != current.project_id:
        connectivity_comparison = "INCOMPATIBLE"
        pin_metadata_comparison = "INCOMPATIBLE"
        component_comparison = "INCOMPATIBLE"
    elif (baseline_snapshot.kicad_version, baseline_snapshot.toolchain_image) != (
        current_snapshot.kicad_version,
        current_snapshot.toolchain_image,
    ):
        connectivity_comparison = "INCOMPATIBLE"
        pin_metadata_comparison = "INCOMPATIBLE"
        component_comparison = "INCOMPATIBLE"
        connectivity_issue = (
            "Baseline and current connectivity snapshots use different exact KiCad versions "
            "or toolchain images"
        )
    else:
        connectivity_comparison = (
            "COMPLETE"
            if baseline_snapshot.coverage == current_snapshot.coverage == "COMPLETE"
            and all(
                state.net is not None or state.explicitly_open
                for snapshot in (baseline_snapshot, current_snapshot)
                for state in snapshot.pin_states.values()
            )
            else "PARTIAL"
        )
        connectivity_changes = compare_connectivity_snapshots(
            baseline_snapshot,
            current_snapshot,
        )
        if (
            baseline_snapshot.pin_metadata_coverage == "COMPLETE"
            and current_snapshot.pin_metadata_coverage == "COMPLETE"
        ):
            pin_metadata_comparison = "COMPLETE"
        elif (
            baseline_snapshot.pin_metadata_coverage == "UNAVAILABLE"
            and current_snapshot.pin_metadata_coverage == "UNAVAILABLE"
        ):
            pin_metadata_comparison = "UNAVAILABLE"
        else:
            pin_metadata_comparison = "PARTIAL"
        pin_metadata_changes = compare_pin_metadata_snapshots(
            baseline_snapshot,
            current_snapshot,
        )
        before_components = baseline_snapshot.component_identities
        after_components = current_snapshot.component_identities
        if (
            before_components is not None
            and after_components is not None
            and component_identity_keys_are_unique(before_components)
            and component_identity_keys_are_unique(after_components)
        ):
            component_comparison = (
                "PARTIAL"
                if any(
                    item.symbol is None
                    for item in (*before_components.values(), *after_components.values())
                )
                else "COMPLETE"
            )
            component_changes = compare_component_identities(before_components, after_components)
    issues = tuple(
        issue
        for issue in (
            _input_issue(baseline, "Baseline"),
            _input_issue(current, "Current"),
            connectivity_issue,
        )
        if issue is not None
    )
    if baseline.project_id != current.project_id:
        issues += ("Baseline and current reports belong to different project IDs",)
    old_board = baseline.board_only_evidence
    new_board = current.board_only_evidence
    if (old_board is None) != (new_board is None):
        issues += ("Baseline and current reports use different evidence lanes",)
    elif (
        old_board is not None
        and new_board is not None
        and (old_board.kicad_version, old_board.toolchain_image)
        != (new_board.kicad_version, new_board.toolchain_image)
    ):
        issues += ("Board-only reports use different exact KiCad versions or toolchain images",)
    # A blocked or unbound report may not contain a complete finding list.
    # Keep the raw rows, but do not infer additions or removals from that list.
    transitions = () if issues else _finding_transitions(baseline, current)

    context_changes: list[str] = []
    if baseline.status != current.status:
        context_changes.append(f"Report status changed: {baseline.status} -> {current.status}")
    if current.status != "PASS":
        context_changes.append(
            f"Current lint report is {current.status}; reconciliation does not accept its findings"
        )
    open_count = sum(item.disposition == "OPEN" for item in current.findings)
    if open_count:
        context_changes.append(
            f"Current report retains {open_count} open finding(s); baseline equality does not accept them"
        )
    old_catalog = baseline.rule_catalog.sha256 if baseline.rule_catalog is not None else None
    new_catalog = current.rule_catalog.sha256 if current.rule_catalog is not None else None
    if old_catalog != new_catalog:
        context_changes.append("Rule catalog digest changed")
    if (baseline.policy_path, baseline.policy_sha256) != (
        current.policy_path,
        current.policy_sha256,
    ):
        context_changes.append("Project lint-policy digest changed")
    if baseline.project_manifest_sha256 != current.project_manifest_sha256:
        context_changes.append("Project manifest digest changed")
    if (baseline.native_status, baseline.native_summary) != (
        current.native_status,
        current.native_summary,
    ):
        context_changes.append("Native validation evidence changed")
    if sorted(baseline.rule_overrides, key=lambda item: item.rule_id) != sorted(
        current.rule_overrides, key=lambda item: item.rule_id
    ):
        context_changes.append("Project rule overrides changed")
    if sorted(baseline.expired_rule_overrides, key=lambda item: item.rule_id) != sorted(
        current.expired_rule_overrides, key=lambda item: item.rule_id
    ):
        context_changes.append("Expired project rule overrides changed")
    if sorted(baseline.stale_ignores, key=lambda item: item.fingerprint) != sorted(
        current.stale_ignores, key=lambda item: item.fingerprint
    ):
        context_changes.append("Stale exact-ignore records changed")
    if (
        baseline.review_date,
        sorted(baseline.expired_ignores, key=lambda item: item.fingerprint),
    ) != (
        current.review_date,
        sorted(current.expired_ignores, key=lambda item: item.fingerprint),
    ):
        context_changes.append("Ignore review date or expired records changed")
    if baseline.issues != current.issues:
        context_changes.append("Report issues changed")
    changed_evidence_fields = tuple(
        name
        for name in DesignLintReport.model_fields
        if name not in _SEPARATELY_COMPARED_FIELDS
        and getattr(baseline, name) != getattr(current, name)
    )
    if changed_evidence_fields:
        context_changes.append("Report evidence changed: " + ", ".join(changed_evidence_fields))
    if old_board is not None and new_board is not None:
        if old_board != new_board:
            context_changes.append("Board-only native evidence changed")
    elif connectivity_comparison == "UNAVAILABLE":
        missing: list[str] = []
        if baseline_snapshot is None:
            missing.append("baseline")
        if current_snapshot is None:
            missing.append("current")
        if baseline.status == "BLOCKED" or current.status == "BLOCKED":
            context_changes.append("Pin-connectivity comparison unavailable: a report is blocked")
        else:
            context_changes.append(
                f"Pin-connectivity comparison unavailable: {', '.join(missing)} report "
                "lacks a native connectivity snapshot"
            )
    elif connectivity_comparison == "PARTIAL":
        context_changes.append(
            "Pin-connectivity comparison is partial; inspect snapshot coverage before "
            "relying on the listed changes"
        )
    elif connectivity_changes:
        context_changes.append(
            f"Native pin connectivity changed for {len(connectivity_changes)} pin(s)"
        )
    if pin_metadata_comparison == "PARTIAL":
        context_changes.append(
            "Pin-role metadata comparison is partial; inspect native function/type coverage"
        )
    elif pin_metadata_comparison == "UNAVAILABLE" and (
        (baseline_snapshot is None) != (current_snapshot is None)
        or (
            baseline_snapshot is not None
            and current_snapshot is not None
            and baseline_snapshot.pin_metadata_coverage != current_snapshot.pin_metadata_coverage
        )
    ):
        context_changes.append("Pin-role metadata comparison is unavailable; refresh the baseline")
    if pin_metadata_changes:
        context_changes.append(
            "Native pin function/electrical-type metadata changed for "
            f"{len(pin_metadata_changes)} pin(s)"
        )
    if component_comparison == "PARTIAL" and (
        component_changes
        or (
            baseline_snapshot is not None
            and current_snapshot is not None
            and baseline_snapshot.component_identities != current_snapshot.component_identities
        )
    ):
        context_changes.append("Component identity comparison lacks native symbol identities")
    elif component_comparison == "UNAVAILABLE" and (
        baseline_snapshot is not None
        and current_snapshot is not None
        and (
            (baseline_snapshot.component_identities is None)
            != (current_snapshot.component_identities is None)
            or any(
                identities is not None and not component_identity_keys_are_unique(identities)
                for identities in (
                    baseline_snapshot.component_identities,
                    current_snapshot.component_identities,
                )
            )
        )
    ):
        context_changes.append("Component identity comparison unavailable; refresh the baseline")
    if component_changes:
        context_changes.append(
            f"Native component identity changed for {len(component_changes)} reference(s)"
        )

    before_sources = baseline.source_hashes
    after_sources = current.source_hashes
    changed_source_paths = tuple(
        sorted(
            path
            for path in before_sources.keys() | after_sources.keys()
            if before_sources.get(path) != after_sources.get(path)
        )
    )
    if changed_source_paths:
        context_changes.append(f"Declared source changed for {len(changed_source_paths)} path(s)")
    if baseline.netlist_sha256 != current.netlist_sha256:
        context_changes.append("Native netlist digest changed")
    changed = (
        any(item.kind != "PERSISTING" for item in transitions)
        or bool(context_changes)
        or bool(connectivity_changes)
        or bool(pin_metadata_changes)
        or bool(component_changes)
    )
    status: Literal["UNCHANGED", "REVIEW", "BLOCKED"] = (
        "BLOCKED" if issues else "REVIEW" if changed else "UNCHANGED"
    )
    issue = "; ".join(issues) if issues else None
    return DesignLintReconciliationReport(
        schema_version="6" if old_board is not None or new_board is not None else "5",
        baseline_board_only_evidence=old_board,
        current_board_only_evidence=new_board,
        status=status,
        baseline_project_id=baseline.project_id,
        current_project_id=current.project_id,
        baseline_report_sha256=_report_sha256(baseline),
        current_report_sha256=_report_sha256(current),
        baseline_status=baseline.status,
        current_status=current.status,
        baseline_native_status=baseline.native_status,
        current_native_status=current.native_status,
        baseline_native_summary=baseline.native_summary,
        current_native_summary=current.native_summary,
        baseline_project_manifest_sha256=baseline.project_manifest_sha256,
        current_project_manifest_sha256=current.project_manifest_sha256,
        baseline_policy_path=baseline.policy_path,
        current_policy_path=current.policy_path,
        baseline_policy_sha256=baseline.policy_sha256,
        current_policy_sha256=current.policy_sha256,
        baseline_source_hashes=dict(sorted(before_sources.items())),
        current_source_hashes=dict(sorted(after_sources.items())),
        changed_source_paths=changed_source_paths,
        baseline_netlist_sha256=baseline.netlist_sha256,
        current_netlist_sha256=current.netlist_sha256,
        baseline_connectivity_sha256=_connectivity_sha256(baseline_snapshot),
        current_connectivity_sha256=_connectivity_sha256(current_snapshot),
        connectivity_comparison=connectivity_comparison,
        connectivity_changes=connectivity_changes,
        pin_metadata_comparison=pin_metadata_comparison,
        pin_metadata_changes=pin_metadata_changes,
        component_identity_comparison=component_comparison,
        component_identity_changes=component_changes,
        baseline_catalog_sha256=old_catalog,
        current_catalog_sha256=new_catalog,
        baseline_rule_overrides=tuple(
            sorted(baseline.rule_overrides, key=lambda item: item.rule_id)
        ),
        current_rule_overrides=tuple(sorted(current.rule_overrides, key=lambda item: item.rule_id)),
        baseline_expired_rule_overrides=tuple(
            sorted(baseline.expired_rule_overrides, key=lambda item: item.rule_id)
        ),
        current_expired_rule_overrides=tuple(
            sorted(current.expired_rule_overrides, key=lambda item: item.rule_id)
        ),
        baseline_stale_ignores=tuple(
            sorted(baseline.stale_ignores, key=lambda item: (item.rule_id, item.fingerprint))
        ),
        current_stale_ignores=tuple(
            sorted(current.stale_ignores, key=lambda item: (item.rule_id, item.fingerprint))
        ),
        baseline_expired_ignores=tuple(
            sorted(baseline.expired_ignores, key=lambda item: (item.rule_id, item.fingerprint))
        ),
        current_expired_ignores=tuple(
            sorted(current.expired_ignores, key=lambda item: (item.rule_id, item.fingerprint))
        ),
        baseline_policy_ignores=baseline.policy_ignores,
        current_policy_ignores=current.policy_ignores,
        baseline_review_date=baseline.review_date,
        current_review_date=current.review_date,
        baseline_findings=_ordered_findings(baseline),
        current_findings=_ordered_findings(current),
        baseline_issues=baseline.issues,
        current_issues=current.issues,
        context_changes=tuple(context_changes),
        transitions=transitions,
        issue=issue,
    )
