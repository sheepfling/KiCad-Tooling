"""Typed source-bound design-lint reconciliation records."""

from __future__ import annotations

from collections.abc import Mapping
from typing import Literal

from pydantic import Field, model_validator

from .design_lint_board_only_evidence import BoardOnlyLintEvidence
from .design_lint_component_identity_models import DesignLintComponentIdentityChange
from .design_lint_connectivity_snapshot_models import (
    DesignLintConnectivityChange,
    DesignLintPinMetadataChange,
)
from .design_lint_finding_models import (
    DesignLintFinding,
    DesignLintIgnore,
    DesignLintRuleOverride,
)
from .design_lint_report_fingerprints import validate_finding_fingerprints
from .design_lint_report_ignores import validate_retained_ignores
from .model_primitives import Digest, Identifier, NonEmptyText, RepositoryPath, StrictModel


class DesignLintFindingTransition(StrictModel):
    """One finding retained on both sides of a baseline comparison."""

    fingerprint: Digest
    kind: Literal["PERSISTING", "NEW", "NO_LONGER_REPORTED", "RECLASSIFIED"]
    baseline: DesignLintFinding | None = None
    current: DesignLintFinding | None = None

    @model_validator(mode="after")
    def transition_has_expected_sides(self) -> DesignLintFindingTransition:
        if self.kind == "NEW" and (self.baseline is not None or self.current is None):
            raise ValueError("A new finding must have only current evidence")
        if self.kind == "NO_LONGER_REPORTED" and (
            self.baseline is None or self.current is not None
        ):
            raise ValueError("A no-longer-reported finding must have only baseline evidence")
        if self.kind in {"PERSISTING", "RECLASSIFIED"} and (
            self.baseline is None or self.current is None
        ):
            raise ValueError("A continuing finding must retain baseline and current evidence")
        if any(
            item is not None and item.fingerprint != self.fingerprint
            for item in (self.baseline, self.current)
        ):
            raise ValueError("Transition fingerprint must match its retained finding evidence")
        if self.kind == "PERSISTING" and self.baseline != self.current:
            raise ValueError(
                "A persisting finding must have identical baseline and current records"
            )
        if self.kind == "RECLASSIFIED" and self.baseline == self.current:
            raise ValueError("A reclassified finding must record a changed finding record")
        return self


class DesignLintReconciliationReport(StrictModel):
    """Finding deltas with both source-bound reports' evidence preserved."""

    schema_version: Literal["1", "2", "3", "4", "5", "6"] = "5"
    lane: Literal["DESIGN_LINT_RECONCILIATION"] = "DESIGN_LINT_RECONCILIATION"
    status: Literal["UNCHANGED", "REVIEW", "BLOCKED"]
    build_authorized: Literal[False] = False
    baseline_project_id: Identifier
    current_project_id: Identifier
    baseline_report_sha256: Digest
    current_report_sha256: Digest
    baseline_status: Literal["PASS", "REVIEW", "FAIL", "BLOCKED"]
    current_status: Literal["PASS", "REVIEW", "FAIL", "BLOCKED"]
    baseline_native_status: Literal["PASS", "FAIL"] | None = None
    current_native_status: Literal["PASS", "FAIL"] | None = None
    baseline_native_summary: str | None = None
    current_native_summary: str | None = None
    baseline_project_manifest_sha256: Digest | None = None
    current_project_manifest_sha256: Digest | None = None
    baseline_policy_path: RepositoryPath | None = None
    current_policy_path: RepositoryPath | None = None
    baseline_policy_sha256: Digest | None = None
    current_policy_sha256: Digest | None = None
    baseline_source_hashes: Mapping[RepositoryPath, Digest] = Field(default_factory=dict)
    current_source_hashes: Mapping[RepositoryPath, Digest] = Field(default_factory=dict)
    changed_source_paths: tuple[RepositoryPath, ...] = ()
    baseline_board_only_evidence: BoardOnlyLintEvidence | None = None
    current_board_only_evidence: BoardOnlyLintEvidence | None = None
    baseline_netlist_sha256: Digest | None = None
    current_netlist_sha256: Digest | None = None
    baseline_connectivity_sha256: Digest | None = None
    current_connectivity_sha256: Digest | None = None
    connectivity_comparison: Literal["COMPLETE", "PARTIAL", "UNAVAILABLE", "INCOMPATIBLE"] = (
        "UNAVAILABLE"
    )
    connectivity_changes: tuple[DesignLintConnectivityChange, ...] = ()
    pin_metadata_comparison: Literal["COMPLETE", "PARTIAL", "UNAVAILABLE", "INCOMPATIBLE"] = (
        "UNAVAILABLE"
    )
    pin_metadata_changes: tuple[DesignLintPinMetadataChange, ...] = ()
    component_identity_comparison: Literal["COMPLETE", "PARTIAL", "UNAVAILABLE", "INCOMPATIBLE"] = (
        "UNAVAILABLE"
    )
    component_identity_changes: tuple[DesignLintComponentIdentityChange, ...] = ()
    baseline_catalog_sha256: Digest | None = None
    current_catalog_sha256: Digest | None = None
    baseline_rule_overrides: tuple[DesignLintRuleOverride, ...] = ()
    current_rule_overrides: tuple[DesignLintRuleOverride, ...] = ()
    baseline_expired_rule_overrides: tuple[DesignLintRuleOverride, ...] = ()
    current_expired_rule_overrides: tuple[DesignLintRuleOverride, ...] = ()
    baseline_stale_ignores: tuple[DesignLintIgnore, ...] = ()
    current_stale_ignores: tuple[DesignLintIgnore, ...] = ()
    baseline_expired_ignores: tuple[DesignLintIgnore, ...] = ()
    current_expired_ignores: tuple[DesignLintIgnore, ...] = ()
    baseline_policy_ignores: tuple[DesignLintIgnore, ...] | None = None
    current_policy_ignores: tuple[DesignLintIgnore, ...] | None = None
    baseline_review_date: str | None = None
    current_review_date: str | None = None
    baseline_findings: tuple[DesignLintFinding, ...] = ()
    current_findings: tuple[DesignLintFinding, ...] = ()
    baseline_issues: tuple[NonEmptyText, ...] = ()
    current_issues: tuple[NonEmptyText, ...] = ()
    context_changes: tuple[NonEmptyText, ...] = ()
    transitions: tuple[DesignLintFindingTransition, ...] = ()
    issue: NonEmptyText | None = None

    @model_validator(mode="after")
    def status_matches_review_evidence(self) -> DesignLintReconciliationReport:
        if self.baseline_board_only_evidence or self.current_board_only_evidence:
            if self.schema_version != "6":
                raise ValueError("Board-only reconciliation evidence requires schema 6")
            for evidence, sources, netlist in (
                (
                    self.baseline_board_only_evidence,
                    self.baseline_source_hashes,
                    self.baseline_netlist_sha256,
                ),
                (
                    self.current_board_only_evidence,
                    self.current_source_hashes,
                    self.current_netlist_sha256,
                ),
            ):
                if evidence is not None:
                    evidence.validate_sources(sources)
                    if netlist is not None:
                        raise ValueError("Board-only reconciliation cannot claim a netlist")
            if self.status != "BLOCKED" and not (
                self.baseline_board_only_evidence and self.current_board_only_evidence
            ):
                raise ValueError("Board-only reconciliation requires evidence on both sides")
        if self.schema_version in {"5", "6"}:
            if self.status != "BLOCKED":
                validate_finding_fingerprints(self.baseline_findings)
                validate_finding_fingerprints(self.current_findings)
            for findings, decisions, stale, expired, day in (
                (
                    self.baseline_findings,
                    self.baseline_policy_ignores,
                    self.baseline_stale_ignores,
                    self.baseline_expired_ignores,
                    self.baseline_review_date,
                ),
                (
                    self.current_findings,
                    self.current_policy_ignores,
                    self.current_stale_ignores,
                    self.current_expired_ignores,
                    self.current_review_date,
                ),
            ):
                if decisions is not None:
                    validate_retained_ignores(findings, decisions, stale, expired, day)
        if self.schema_version in {"4", "5", "6"}:
            if self.status == "UNCHANGED" and (
                self.current_status != "PASS"
                or any(item.disposition == "OPEN" for item in self.current_findings)
            ):
                raise ValueError(
                    "Unchanged reconciliation requires a passing current report without open findings"
                )
            for path, digest in (
                (self.baseline_policy_path, self.baseline_policy_sha256),
                (self.current_policy_path, self.current_policy_sha256),
            ):
                if (path is None) != (digest is None):
                    raise ValueError(
                        "Reconciliation policy path and digest must be retained together"
                    )
            expected_paths = tuple(
                sorted(
                    path
                    for path in self.baseline_source_hashes.keys()
                    | self.current_source_hashes.keys()
                    if self.baseline_source_hashes.get(path) != self.current_source_hashes.get(path)
                )
            )
            if self.changed_source_paths != expected_paths:
                raise ValueError("Changed source paths must match retained source hashes")
        if self.schema_version in {"4", "5", "6"} and self.status != "BLOCKED":
            for label, findings, retained in (
                (
                    "baseline",
                    self.baseline_findings,
                    tuple(row.baseline for row in self.transitions if row.baseline is not None),
                ),
                (
                    "current",
                    self.current_findings,
                    tuple(row.current for row in self.transitions if row.current is not None),
                ),
            ):
                if len({item.fingerprint for item in findings}) != len(findings):
                    raise ValueError(f"Reconciled {label} findings must have unique fingerprints")
                if sorted(findings, key=lambda item: item.fingerprint) != sorted(
                    retained, key=lambda item: item.fingerprint
                ):
                    raise ValueError(f"Reconciliation transitions must retain all {label} findings")
            if len({row.fingerprint for row in self.transitions}) != len(self.transitions):
                raise ValueError("Reconciliation transitions must have unique fingerprints")
        if self.status == "BLOCKED" and self.transitions:
            raise ValueError("Blocked reconciliation cannot classify finding transitions")
        if (
            self.connectivity_comparison in {"UNAVAILABLE", "INCOMPATIBLE"}
            and self.connectivity_changes
        ):
            raise ValueError("Unavailable connectivity comparison cannot contain pin changes")
        if (
            self.pin_metadata_comparison in {"UNAVAILABLE", "INCOMPATIBLE"}
            and self.pin_metadata_changes
        ):
            raise ValueError("Unavailable metadata comparison cannot contain pin changes")
        if self.baseline_project_id != self.current_project_id and (
            self.status != "BLOCKED"
            or self.connectivity_changes
            or self.pin_metadata_changes
            or self.component_identity_changes
        ):
            raise ValueError("Cross-project reconciliation must block without pin changes")
        if self.status == "BLOCKED" and self.issue is None:
            raise ValueError("Blocked reconciliation must explain its evidence gap")
        if self.status != "BLOCKED" and self.issue is not None:
            raise ValueError("Only blocked reconciliation may carry an issue")
        changed = any(item.kind != "PERSISTING" for item in self.transitions)
        changed = (
            changed
            or bool(self.context_changes)
            or bool(self.connectivity_changes)
            or bool(self.pin_metadata_changes)
            or bool(self.component_identity_changes)
        )
        if self.status == "UNCHANGED" and changed:
            raise ValueError("Unchanged reconciliation cannot contain finding or context changes")
        if self.status == "REVIEW" and not changed:
            raise ValueError("Review reconciliation must contain a finding or context change")
        if self.connectivity_comparison == "INCOMPATIBLE" and self.status != "BLOCKED":
            raise ValueError("Incompatible connectivity snapshots must block reconciliation")
        if self.pin_metadata_comparison == "INCOMPATIBLE" and self.status != "BLOCKED":
            raise ValueError("Incompatible pin metadata snapshots must block reconciliation")
        if (
            self.component_identity_comparison in {"UNAVAILABLE", "INCOMPATIBLE"}
            and self.component_identity_changes
        ):
            raise ValueError("Unavailable component identity comparison cannot contain changes")
        if self.component_identity_comparison == "INCOMPATIBLE" and self.status != "BLOCKED":
            raise ValueError("Incompatible component identities must block reconciliation")
        return self
