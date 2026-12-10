"""Cross-check schematic geometry evidence against its aggregate report identity."""

from __future__ import annotations

from dataclasses import dataclass
from typing import get_args

from .design_lint_finding_models import DesignLintFinding
from .design_lint_report_candidate_validation import validate_report_candidate_projection
from .design_lint_schematic_geometry import schematic_geometry_candidates
from .model_primitives import Digest
from .schematic_geometry_models import SchematicGeometryCoverage, SchematicGeometryRuleId
from .schematic_geometry_report_source_models import SchematicGeometryReportSource
from .schematic_geometry_report_source_projection import restore_schematic_geometry_scan
from .schematic_geometry_source import source_tree_sha256
from .source_state_models import PathDigestInventory

_SCHEMATIC_GEOMETRY_RULE_IDS = frozenset(get_args(SchematicGeometryRuleId))


@dataclass(frozen=True, slots=True)
class SchematicGeometrySourceRowsValidationInput:
    """Typed scan observations and report rows to reconcile at the report boundary."""

    coverage: SchematicGeometryCoverage
    source: SchematicGeometryReportSource | None
    findings: tuple[DesignLintFinding, ...]
    report_netlist_sha256: Digest | None
    require_source_rows: bool
    findings_complete: bool


def validate_schematic_geometry_source_rows(
    inputs: SchematicGeometrySourceRowsValidationInput,
) -> None:
    """Rebuild every schematic candidate from retained typed scan observations."""
    geometry_findings = tuple(
        finding for finding in inputs.findings if finding.rule_id in _SCHEMATIC_GEOMETRY_RULE_IDS
    )
    has_scan_identity = any(
        value is not None
        for value in (
            inputs.coverage.source_path,
            inputs.coverage.source_sha256,
            inputs.coverage.source_tree_sha256,
            inputs.coverage.kicad_version,
        )
    )
    if inputs.source is None:
        if inputs.require_source_rows and (has_scan_identity or geometry_findings):
            raise ValueError("Design-lint schema v34 requires schematic geometry source rows")
        return
    if not inputs.require_source_rows:
        raise ValueError("Schematic geometry source rows require report schema version 34")

    source = inputs.source
    coverage = inputs.coverage
    if (
        source.source_path != coverage.source_path
        or source.source_sha256 != coverage.source_sha256
        or source.source_tree_sha256 != coverage.source_tree_sha256
        or source.source_bindings != coverage.source_bindings
        or source.netlist_sha256 != coverage.netlist_sha256
        or source.kicad_version != coverage.kicad_version
        or source.schematic_version != coverage.schematic_version
        or source.netlist_sha256 != inputs.report_netlist_sha256
    ):
        raise ValueError("Schematic geometry source rows must match coverage and report identity")

    if inputs.findings_complete:
        validate_report_candidate_projection(
            inputs.findings,
            schematic_geometry_candidates(restore_schematic_geometry_scan(source)),
            _SCHEMATIC_GEOMETRY_RULE_IDS,
            "Schematic geometry findings must match retained typed source observations",
        )


def validate_schematic_geometry_finding_count(
    coverage: SchematicGeometryCoverage,
    findings: tuple[DesignLintFinding, ...],
    *,
    complete: bool,
) -> None:
    """Reconcile scanned geometry candidate totals with the report finding rows."""
    if not complete or coverage.status not in {"COMPLETE", "PARTIAL", "UNSUPPORTED"}:
        return
    observed_count = sum(finding.rule_id in _SCHEMATIC_GEOMETRY_RULE_IDS for finding in findings)
    if observed_count != coverage.finding_count:
        raise ValueError("Schematic geometry finding count must match report findings")


def validate_schematic_geometry_source_identity(
    coverage: SchematicGeometryCoverage,
    *,
    source_hashes: PathDigestInventory,
    report_netlist_sha256: Digest | None,
) -> None:
    """Require scanned geometry to describe the same schematic bytes and native netlist."""
    if coverage.status not in {"COMPLETE", "PARTIAL", "UNSUPPORTED"}:
        return
    if (
        coverage.source_path is None
        or coverage.source_sha256 is None
        or coverage.source_tree_sha256 is None
    ):
        raise ValueError("Scanned schematic geometry must identify its source tree")

    if source_hashes.get(coverage.source_path) != coverage.source_sha256:
        raise ValueError("Schematic geometry root source must match this report's source inventory")

    bound_hashes: dict[str, Digest] = {}
    for binding in coverage.source_bindings:
        previous = bound_hashes.setdefault(binding.source_path, binding.source_sha256)
        if previous != binding.source_sha256:
            raise ValueError("Schematic geometry source bindings contain conflicting file hashes")
        if source_hashes.get(binding.source_path) != binding.source_sha256:
            raise ValueError(
                "Schematic geometry source bindings must match this report's source inventory"
            )

    if coverage.source_tree_sha256 != source_tree_sha256(bound_hashes):
        raise ValueError("Schematic geometry source-tree digest must match its source bindings")
    if report_netlist_sha256 is None or coverage.netlist_sha256 != report_netlist_sha256:
        raise ValueError("Schematic geometry coverage must use this report's native netlist")
