"""Readable output for source-bound design-lint reconciliation."""

from __future__ import annotations

from .design_lint_component_identity_models import NativeComponentIdentity
from .design_lint_connectivity_snapshot_models import (
    DesignLintConnectivityChange,
    DesignLintPinMetadataChange,
    NativePinMetadata,
    NetlistPinConnectivityState,
)
from .design_lint_finding_models import DesignLintFinding
from .design_lint_reconciliation_models import (
    DesignLintFindingTransition,
    DesignLintReconciliationReport,
)


def _finding_lines(label: str, finding: DesignLintFinding) -> list[str]:
    lines = [
        (
            f"  {label}: {finding.disposition} [{finding.rule_id}] {finding.subject} "
            f"({finding.fingerprint})"
        ),
        f"    {finding.message}",
    ]
    lines.extend(
        f"    {name}: {', '.join(values) or '<unconnected>'}"
        for name, values in sorted(finding.evidence.items())
    )
    if finding.reason:
        lines.append(f"    Reason: {finding.reason}")
    return lines


def _transition_lines(item: DesignLintFindingTransition) -> list[str]:
    lines = [f"{item.kind} ({item.fingerprint})"]
    if item.baseline is not None:
        lines.extend(_finding_lines("baseline", item.baseline))
    if item.current is not None:
        lines.extend(_finding_lines("current", item.current))
    return lines


def _connectivity_state_text(state: NetlistPinConnectivityState | None) -> str:
    if state is None:
        return "<pin absent>"
    net = state.net or "<unconnected>"
    peers = ", ".join(state.peers) or "<none>"
    return f"net={net}; peers={peers}"


def _connectivity_change_lines(item: DesignLintConnectivityChange) -> list[str]:
    return [
        (
            f"  {item.kind} {item.pin}: "
            f"[{_connectivity_state_text(item.baseline)}] -> "
            f"[{_connectivity_state_text(item.current)}]"
        )
    ]


def _pin_metadata_text(metadata: NativePinMetadata) -> str:
    return (
        f"function={metadata.function or '<unnamed>'}; "
        f"electrical_type={metadata.electrical_type or '<unavailable>'}"
    )


def _pin_metadata_change_lines(item: DesignLintPinMetadataChange) -> list[str]:
    return [
        (
            f"  PIN_METADATA_CHANGED {item.pin} ({', '.join(item.fields_changed)}): "
            f"[{_pin_metadata_text(item.baseline)}] -> [{_pin_metadata_text(item.current)}]"
        )
    ]


def _component_identity_text(item: NativeComponentIdentity | None) -> str:
    if item is None:
        return "<component absent>"
    return (
        f"value={item.value}, footprint={item.footprint or '<none>'}, "
        f"part_id={item.part_id or '<none>'}, symbol={item.symbol or '<unavailable>'}, dnp={item.dnp}"
    )


def reconciliation_text(report: DesignLintReconciliationReport) -> str:
    """Render each finding transition with its baseline/current evidence intact."""
    lines = [
        f"Design-lint reconciliation: {report.status}",
        f"Project IDs: {report.baseline_project_id} -> {report.current_project_id}",
        f"Report SHA-256: {report.baseline_report_sha256} -> {report.current_report_sha256}",
        f"Report status: {report.baseline_status} -> {report.current_status}",
        f"Native validation status: {report.baseline_native_status} -> {report.current_native_status}",
        f"Rule catalog SHA-256: {report.baseline_catalog_sha256} -> {report.current_catalog_sha256}",
        f"Source-bound paths changed: {len(report.changed_source_paths)}",
        f"Findings compared: {len(report.transitions)}",
        (
            f"Pin-connectivity comparison: {report.connectivity_comparison} "
            f"({len(report.connectivity_changes)} changed pins)"
        ),
        (
            f"Pin-role metadata comparison: {report.pin_metadata_comparison} "
            f"({len(report.pin_metadata_changes)} changed pins)"
        ),
        (
            f"Component identity comparison: {report.component_identity_comparison} "
            f"({len(report.component_identity_changes)} changed references)"
        ),
    ]
    for label, evidence in (
        ("baseline", report.baseline_board_only_evidence),
        ("current", report.current_board_only_evidence),
    ):
        if evidence is not None:
            lines.append(
                f"{label.capitalize()} board-only DRC: {evidence.drc_sha256}; "
                f"KiCad {evidence.kicad_version}; receipt {evidence.summary_sha256}"
            )
    if report.changed_source_paths:
        lines.extend(f"  Source changed: {path}" for path in report.changed_source_paths)
    if report.baseline_netlist_sha256 != report.current_netlist_sha256:
        lines.append(
            "Native netlist SHA-256 changed: "
            f"{report.baseline_netlist_sha256 or 'unavailable'} -> "
            f"{report.current_netlist_sha256 or 'unavailable'}"
        )
    for change in report.context_changes:
        lines.append(f"Context change: {change}")
    for label, overrides in (
        ("baseline", report.baseline_expired_rule_overrides),
        ("current", report.current_expired_rule_overrides),
    ):
        for override in overrides:
            lines.append(
                f"Expired {label} override: {override.rule_id} "
                f"({override.mode}, valid through {override.valid_through}) {override.reason}"
            )
    if report.baseline_review_date != report.current_review_date:
        lines.append(f"Review date: {report.baseline_review_date} -> {report.current_review_date}")
    for label, ignores in (
        ("baseline", report.baseline_policy_ignores),
        ("current", report.current_policy_ignores),
    ):
        if ignores is not None:
            lines.append(f"Retained {label} exact ignores: {len(ignores)}")
    for label, ignores in (
        ("baseline", report.baseline_expired_ignores),
        ("current", report.current_expired_ignores),
    ):
        for ignore in ignores:
            lines.append(
                f"Expired {label} ignore: {ignore.rule_id} ({ignore.fingerprint}, "
                f"valid through {ignore.valid_through}) {ignore.reason}"
            )
    if report.issue is not None:
        lines.append(f"Issue: {report.issue}")
    if not report.transitions:
        lines.append("No finding transitions.")
        if report.baseline_findings or report.current_findings:
            lines.append("Unmatched raw findings (comparison unavailable):")
            for item in report.baseline_findings:
                lines.extend(_finding_lines("baseline", item))
            for item in report.current_findings:
                lines.extend(_finding_lines("current", item))
    for item in report.transitions:
        lines.extend(_transition_lines(item))
    for item in report.connectivity_changes:
        lines.extend(_connectivity_change_lines(item))
    for item in report.pin_metadata_changes:
        lines.extend(_pin_metadata_change_lines(item))
    for component in report.component_identity_changes:
        lines.append(
            f"  {component.kind} {component.reference} ({', '.join(component.fields_changed)}): "
            f"[{_component_identity_text(component.baseline)}] -> "
            f"[{_component_identity_text(component.current)}]"
        )
    return "\n".join(lines)
