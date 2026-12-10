"""Source-bound schematic geometry capture and rule coverage."""

from __future__ import annotations

from collections.abc import Mapping
from dataclasses import dataclass
from pathlib import Path
from types import MappingProxyType
from typing import Literal

from .contract_coach_models import ContractCoachReport
from .contracts import repo_path
from .design_lint_rule_mode_index import DesignLintRuleModeIndex
from .discovery import ProjectConfig
from .schematic_geometry import (
    SchematicGeometryScan,
    scan_schematic_geometry_tree,
)
from .schematic_geometry_models import (
    SchematicGeometryCoverage,
    SchematicGeometryRuleCoverageStatus,
    SchematicGeometryRuleId,
    SchematicGeometryRuleMode,
    SchematicGeometrySourceBinding,
)
from .schematic_geometry_source import source_tree_sha256
from .schematic_source_tree import verified_schematic_sources

SCHEMATIC_GEOMETRY_RULE_IDS: tuple[SchematicGeometryRuleId, ...] = (
    "schematic.wire_end_on_pin_line",
    "schematic.pin_tip_on_wire_interior",
    "schematic.wire_endpoint_near_pin_tip",
    "schematic.label_near_wire_endpoint",
    "schematic.unmarked_wire_crossing",
    "schematic.unmarked_t_junction",
    "schematic.coincident_text_anchors",
    "schematic.free_text_overlap",
    "schematic.free_text_over_wire",
    "schematic.free_text_over_symbol_body",
    "schematic.wire_through_symbol_body",
)


@dataclass(frozen=True, slots=True)
class SchematicGeometryScanResult:
    """Keep a captured scan adjacent to the coverage derived from that scan."""

    scan: SchematicGeometryScan | None
    coverage: SchematicGeometryCoverage


@dataclass(frozen=True, slots=True)
class SchematicGeometryRuleModeSelection:
    """Capture catalog-resolved schematic modes and explicit opt-in together."""

    configured: bool
    by_rule: Mapping[SchematicGeometryRuleId, SchematicGeometryRuleMode]

    def __post_init__(self) -> None:
        object.__setattr__(self, "by_rule", MappingProxyType(dict(self.by_rule)))

    @classmethod
    def from_index(
        cls,
        rule_modes: DesignLintRuleModeIndex,
    ) -> SchematicGeometryRuleModeSelection:
        return cls(
            configured=rule_modes.has_any_override(SCHEMATIC_GEOMETRY_RULE_IDS),
            by_rule={
                rule_id: rule_modes.mode_for(rule_id) for rule_id in SCHEMATIC_GEOMETRY_RULE_IDS
            },
        )

    @property
    def active_modes(self) -> tuple[SchematicGeometryRuleMode, ...]:
        return tuple(mode for mode in self.by_rule.values() if mode != "off")

    @property
    def overall_mode(self) -> Literal["review", "block", "off"] | None:
        if not self.configured:
            return None
        if not self.active_modes:
            return "off"
        return "block" if "block" in self.active_modes else "review"


def resolve_schematic_geometry_coverage(
    *,
    scan: SchematicGeometryScan | None,
    supplied: SchematicGeometryCoverage | None,
    netlist_sha256: str | None,
    source_hashes: Mapping[str, str],
    rule_modes: DesignLintRuleModeIndex,
) -> SchematicGeometryCoverage:
    """Bind geometry coverage to the current scan, netlist, and authored rule modes."""
    mode_selection = SchematicGeometryRuleModeSelection.from_index(rule_modes)
    effective_modes = mode_selection.by_rule
    if scan is not None:
        current = schematic_geometry_coverage(scan, netlist_sha256, mode_selection)
        bound_hashes: dict[str, str] = {}
        binding_issue: str | None = None
        for binding in scan.source_bindings:
            previous = bound_hashes.setdefault(binding.source_path, binding.source_sha256)
            if previous != binding.source_sha256:
                binding_issue = (
                    "Schematic geometry source bindings contain conflicting file digests"
                )
                break
        if binding_issue is not None:
            return current.model_copy(update={"status": "BLOCKED", "issue": binding_issue})
        if scan.source_tree_sha256 != source_tree_sha256(bound_hashes):
            binding_issue = "Schematic geometry source-tree digest does not match its file bindings"
        elif current.status != "DISABLED" and not source_hashes:
            binding_issue = (
                "Schematic geometry source bindings cannot be compared without current native "
                "source hashes"
            )
        elif current.status != "DISABLED":
            stale_paths = tuple(
                sorted(
                    path
                    for path, source_sha256 in bound_hashes.items()
                    if source_hashes.get(path) != source_sha256
                )
            )
            if stale_paths:
                binding_issue = (
                    "Schematic geometry source bindings differ from current native source hashes: "
                    + ", ".join(stale_paths)
                )
        if binding_issue is not None:
            return current.model_copy(update={"status": "BLOCKED", "issue": binding_issue})
        if supplied is not None and supplied != current:
            return current.model_copy(
                update={
                    "status": "BLOCKED",
                    "issue": (
                        "Supplied schematic geometry coverage does not match the current scan, "
                        "native netlist, or authored rule modes"
                    ),
                }
            )
        return current

    if not mode_selection.configured:
        return SchematicGeometryCoverage()

    mode = mode_selection.overall_mode
    if mode == "off":
        return SchematicGeometryCoverage(
            status="DISABLED",
            mode="off",
            rule_modes=effective_modes,
            rule_coverage={rule_id: "DISABLED" for rule_id in SCHEMATIC_GEOMETRY_RULE_IDS},
        )

    assert mode in {"review", "block"}
    if (
        supplied is not None
        and supplied.status == "BLOCKED"
        and supplied.mode == mode
        and supplied.rule_modes == effective_modes
        and supplied.netlist_sha256 == netlist_sha256
    ):
        return supplied

    return SchematicGeometryCoverage(
        status="BLOCKED",
        mode=mode,
        rule_modes=effective_modes,
        netlist_sha256=netlist_sha256,
        issue="Opted-in schematic geometry cannot be evaluated without its current source scan",
    )


def schematic_geometry_coverage(
    scan: SchematicGeometryScan,
    netlist_sha256: str | None,
    mode_selection: SchematicGeometryRuleModeSelection,
) -> SchematicGeometryCoverage:
    """Report completeness only for the schematic geometry rules the project enabled."""
    rule_modes = mode_selection.by_rule
    counts = {
        "schematic.wire_end_on_pin_line": len(scan.findings),
        "schematic.pin_tip_on_wire_interior": len(scan.pin_tip_on_wire_interiors),
        "schematic.wire_endpoint_near_pin_tip": len(scan.wire_endpoints_near_pin_tips),
        "schematic.label_near_wire_endpoint": len(scan.labels_near_wire_endpoints),
        "schematic.unmarked_wire_crossing": len(scan.unmarked_wire_crossings),
        "schematic.unmarked_t_junction": len(scan.unmarked_t_junctions),
        "schematic.coincident_text_anchors": len(scan.coincident_text_anchors),
        "schematic.free_text_overlap": len(scan.free_text_overlaps),
        "schematic.free_text_over_wire": len(scan.free_text_wire_overlaps),
        "schematic.free_text_over_symbol_body": len(scan.free_text_symbol_body_overlaps),
        "schematic.wire_through_symbol_body": len(scan.wires_through_symbol_bodies),
    }
    rule_coverage: dict[SchematicGeometryRuleId, SchematicGeometryRuleCoverageStatus] = {}
    active_issues: dict[SchematicGeometryRuleId, tuple[str, ...]] = {}
    for rule_id in SCHEMATIC_GEOMETRY_RULE_IDS:
        mode = rule_modes[rule_id]
        if mode == "off":
            rule_coverage[rule_id] = "DISABLED"
            continue
        issues = scan.unsupported_by_rule.get(rule_id, ())
        if not scan.unsupported_by_rule and scan.status in {"PARTIAL", "UNSUPPORTED"}:
            issues = scan.unsupported
        if scan.status == "UNSUPPORTED":
            rule_coverage[rule_id] = "UNSUPPORTED"
            active_issues[rule_id] = issues or scan.unsupported
        elif issues:
            rule_coverage[rule_id] = "PARTIAL"
            active_issues[rule_id] = issues
        else:
            rule_coverage[rule_id] = "COMPLETE"

    active_rules: tuple[SchematicGeometryRuleId, ...] = tuple(
        rule_id for rule_id in SCHEMATIC_GEOMETRY_RULE_IDS if rule_modes[rule_id] != "off"
    )
    active_statuses = tuple(rule_coverage[rule_id] for rule_id in active_rules)
    status: Literal["COMPLETE", "PARTIAL", "UNSUPPORTED", "DISABLED"] = (
        "DISABLED"
        if not active_rules
        else "UNSUPPORTED"
        if "UNSUPPORTED" in active_statuses
        else "PARTIAL"
        if "PARTIAL" in active_statuses
        else "COMPLETE"
    )
    mode: Literal["review", "block", "off"] = (
        "off"
        if not active_rules
        else "block"
        if any(rule_modes[rule_id] == "block" for rule_id in active_rules)
        else "review"
    )
    return SchematicGeometryCoverage(
        status=status,
        mode=mode,
        rule_modes=rule_modes,
        rule_coverage=rule_coverage,
        unsupported_by_rule=active_issues,
        source_path=scan.source_path,
        source_sha256=scan.source_sha256,
        source_tree_sha256=scan.source_tree_sha256,
        source_bindings=tuple(
            SchematicGeometrySourceBinding(
                source_path=item.source_path,
                source_sha256=item.source_sha256,
                sheet_instance_path=item.sheet_instance_path,
                sheet_path=item.sheet_path,
            )
            for item in scan.source_bindings
        ),
        netlist_sha256=netlist_sha256,
        kicad_version=scan.kicad_version,
        schematic_version=scan.schematic_version,
        finding_count=sum(counts.values()),
        unsupported=tuple(sorted({issue for issues in active_issues.values() for issue in issues})),
    )


def scan_schematic_geometry(
    root: Path,
    config: ProjectConfig,
    coach: ContractCoachReport,
    rule_modes: DesignLintRuleModeIndex,
) -> SchematicGeometryScanResult:
    """Run geometry only for explicit project opt-in and bind it to native evidence."""
    mode_selection = SchematicGeometryRuleModeSelection.from_index(rule_modes)
    if not mode_selection.configured:
        return SchematicGeometryScanResult(None, SchematicGeometryCoverage())
    effective_modes = mode_selection.by_rule
    mode = mode_selection.overall_mode
    if mode == "off":
        return SchematicGeometryScanResult(
            None,
            SchematicGeometryCoverage(
                status="DISABLED",
                mode="off",
                rule_modes=effective_modes,
                rule_coverage={rule_id: "DISABLED" for rule_id in SCHEMATIC_GEOMETRY_RULE_IDS},
            ),
        )
    assert mode in {"review", "block"}

    relative_path: str | None = None
    expected_source_hash: str | None = None
    try:
        schematic_relative = Path(config.project).with_suffix(".kicad_sch").as_posix()
        if coach.netlist_sha256 is None or coach.observed is None:
            raise ValueError("Source-bound native netlist evidence is unavailable")
        source_path = repo_path(root, schematic_relative)
        relative_path = source_path.relative_to(root).as_posix()
        project_directory = source_path.parent.relative_to(root).as_posix()
        expected_source_hash = coach.source_hashes.get(relative_path)
        if expected_source_hash is None:
            raise ValueError(
                "Primary schematic is absent from the source-bound native summary hashes"
            )

        source_tree = verified_schematic_sources(
            root, relative_path, project_directory, coach.source_hashes
        )

        unconnected_pins = frozenset(
            pin for pins in coach.observed.unconnected_nets.values() for pin in pins
        )
        scan = scan_schematic_geometry_tree(
            source_tree.source_contents_by_path,
            root_path=source_tree.root_path,
            project_directory=source_tree.project_directory,
            project_name=source_path.stem,
            kicad_version=config.kicad_version,
            unconnected_pins=unconnected_pins,
        )
        source_files = source_tree.source_files_by_path
        if any(
            binding.source_path not in source_files
            or source_files[binding.source_path].source_sha256 != binding.source_sha256
            for binding in scan.source_bindings
        ):
            raise ValueError("Geometry scan returned an unbound hierarchical source instance")
        if scan.source_sha256 != expected_source_hash:
            raise ValueError("Geometry scan source hash differs from native source evidence")
        coverage = schematic_geometry_coverage(scan, coach.netlist_sha256, mode_selection)
        return SchematicGeometryScanResult(scan, coverage)
    except (OSError, ValueError, TypeError) as exc:
        return SchematicGeometryScanResult(
            None,
            SchematicGeometryCoverage(
                status="BLOCKED",
                mode=mode,
                rule_modes=effective_modes,
                source_path=relative_path,
                source_sha256=expected_source_hash,
                netlist_sha256=coach.netlist_sha256,
                kicad_version=config.kicad_version,
                issue=f"Could not bind schematic geometry to native evidence: {exc}",
            ),
        )
