"""Share one source capture between enabled hierarchical review rules."""

from pathlib import Path

from .design_lint_bus_entry_attachment import RULE_ID as BUS_ENTRY_RULE
from .design_lint_bus_entry_attachment import bus_entry_attachment_candidates
from .design_lint_degenerate_segments import RULE_ID as SEGMENT_RULE
from .design_lint_degenerate_segments import degenerate_segment_candidates
from .design_lint_duplicate_junctions import RULE_ID as DUPLICATE_JUNCTION_RULE
from .design_lint_duplicate_junctions import duplicate_junction_candidates
from .design_lint_duplicate_no_connects import RULE_ID as DUPLICATE_NC_RULE
from .design_lint_duplicate_no_connects import duplicate_no_connect_candidates
from .design_lint_finding_models import DesignLintRuleOverride
from .design_lint_hierarchical_conflicts import (
    RULE_ID as CONFLICT_RULE,
)
from .design_lint_hierarchical_conflicts import (
    HierarchicalConflictCandidate,
    HierarchicalConflictIncomplete,
    hierarchical_conflict_candidates,
)
from .design_lint_hierarchical_duplicate_pins import (
    RULE_ID as DUPLICATE_RULE,
)
from .design_lint_hierarchical_duplicate_pins import (
    DuplicateSheetPinIncomplete,
    DuplicateSheetPinIncompleteCandidate,
    duplicate_sheet_pin_candidates,
)
from .design_lint_hierarchical_labels import hierarchical_label_candidates
from .design_lint_hierarchical_shapes import hierarchical_shape_candidates
from .design_lint_label_anchor_collisions import RULE_ID as LABEL_COLLISION_RULE
from .design_lint_label_anchor_collisions import label_anchor_collision_candidates
from .design_lint_label_interior import RULE_ID as LABEL_INTERIOR_RULE
from .design_lint_label_interior import label_interior_candidates
from .design_lint_no_connect_label import RULE_ID as NO_CONNECT_LABEL_RULE
from .design_lint_no_connect_label import no_connect_label_candidates
from .design_lint_no_connect_wire import RULE_ID as NO_CONNECT_RULE
from .design_lint_no_connect_wire import no_connect_wire_candidates
from .design_lint_object_identity import RULE_ID as IDENTITY_RULE
from .design_lint_object_identity import schematic_identity_collision_candidates
from .design_lint_orphan_junctions import RULE_ID as JUNCTION_RULE
from .design_lint_orphan_junctions import orphan_junction_candidates
from .design_lint_orphan_labels import RULE_ID as ORPHAN_LABEL_RULE
from .design_lint_orphan_labels import orphan_label_candidates
from .design_lint_orphan_no_connect import RULE_ID as ORPHAN_NC_RULE
from .design_lint_orphan_no_connect import orphan_no_connect_candidates
from .design_lint_sheet_pin_geometry import RULE_ID as GEOMETRY_RULE
from .design_lint_sheet_pin_geometry import sheet_pin_geometry_candidates
from .design_lint_sheet_pin_interior import RULE_ID as INTERIOR_RULE
from .design_lint_sheet_pin_interior import sheet_pin_interior_candidates
from .design_lint_types import Candidate
from .design_lint_wire_overlap import RULE_ID as WIRE_OVERLAP_RULE
from .design_lint_wire_overlap import wire_overlap_candidates
from .schematic_geometry_models import VerifiedSchematicSourceTree
from .schematic_hierarchical_labels import HierarchicalBoundary, hierarchical_boundaries_from_tree
from .schematic_source_tree import verified_schematic_sources
from .source_state_models import SourceHashInventory

_HIERARCHY_RULES = frozenset(
    {
        "schematic.hierarchical_label_mismatch",
        DUPLICATE_RULE,
        CONFLICT_RULE,
        GEOMETRY_RULE,
        INTERIOR_RULE,
        LABEL_INTERIOR_RULE,
        WIRE_OVERLAP_RULE,
        BUS_ENTRY_RULE,
        NO_CONNECT_RULE,
        NO_CONNECT_LABEL_RULE,
        LABEL_COLLISION_RULE,
        JUNCTION_RULE,
        ORPHAN_NC_RULE,
        ORPHAN_LABEL_RULE,
        SEGMENT_RULE,
        DUPLICATE_NC_RULE,
        DUPLICATE_JUNCTION_RULE,
        IDENTITY_RULE,
        "schematic.hierarchical_label_shape_mismatch",
    }
)


def hierarchical_review_candidates(
    root: Path,
    root_path: str,
    project_directory: str,
    hashes: SourceHashInventory,
    netlist_sha256: str | None,
    version: str,
    rules: tuple[DesignLintRuleOverride, ...],
) -> tuple[Candidate, ...]:
    """Capture once when at least one supported hierarchy rule is enabled."""
    if not any(rule.rule_id in _HIERARCHY_RULES and rule.mode != "off" for rule in rules):
        return ()
    boundaries: tuple[HierarchicalBoundary, ...] | None = None
    tree: VerifiedSchematicSourceTree | None = None
    issue: str | None = None
    if version in {"10.0.0", "10.0.5"}:
        try:
            tree = verified_schematic_sources(root, root_path, project_directory, hashes)
            boundaries = hierarchical_boundaries_from_tree(tree)
        except (OSError, ValueError, TypeError, KeyError) as exc:
            issue = f"{type(exc).__name__}: {exc}"
    duplicate_enabled = any(rule.rule_id == DUPLICATE_RULE and rule.mode != "off" for rule in rules)
    duplicates: tuple[Candidate, ...] = ()
    if duplicate_enabled:
        if boundaries is None:
            duplicates = (
                DuplicateSheetPinIncompleteCandidate.from_source(
                    DuplicateSheetPinIncomplete(
                        root_path,
                        hashes.get(root_path),
                        version,
                        issue or "Unsupported exact KiCad version",
                    )
                ),
            )
        else:
            duplicates = duplicate_sheet_pin_candidates(boundaries)
    geometry = (
        sheet_pin_geometry_candidates(
            root, root_path, project_directory, hashes, version, boundaries, issue, tree
        )
        if any(rule.rule_id == GEOMETRY_RULE and rule.mode != "off" for rule in rules)
        else ()
    )
    conflicts: tuple[Candidate, ...] = ()
    if any(rule.rule_id == CONFLICT_RULE and rule.mode != "off" for rule in rules):
        if boundaries is None:
            conflicts = (
                HierarchicalConflictCandidate.from_source(
                    HierarchicalConflictIncomplete(
                        root_path,
                        hashes.get(root_path),
                        version,
                        issue or "Unsupported exact KiCad version",
                    )
                ),
            )
        else:
            try:
                conflicts = hierarchical_conflict_candidates(boundaries)
            except ValueError as exc:
                conflicts = (
                    HierarchicalConflictCandidate.from_source(
                        HierarchicalConflictIncomplete(
                            root_path, hashes.get(root_path), version, str(exc)
                        )
                    ),
                )
    return (
        *(
            duplicate_junction_candidates(
                root, root_path, hashes, version, tree if boundaries is not None else None
            )
            if any(rule.rule_id == DUPLICATE_JUNCTION_RULE and rule.mode != "off" for rule in rules)
            else ()
        ),
        *(
            degenerate_segment_candidates(
                root, root_path, hashes, version, tree if boundaries is not None else None
            )
            if any(rule.rule_id == SEGMENT_RULE and rule.mode != "off" for rule in rules)
            else ()
        ),
        *(
            orphan_label_candidates(
                root, root_path, hashes, version, tree if boundaries is not None else None
            )
            if any(rule.rule_id == ORPHAN_LABEL_RULE and rule.mode != "off" for rule in rules)
            else ()
        ),
        *(
            orphan_no_connect_candidates(
                root, root_path, hashes, version, tree if boundaries is not None else None
            )
            if any(rule.rule_id == ORPHAN_NC_RULE and rule.mode != "off" for rule in rules)
            else ()
        ),
        *(
            orphan_junction_candidates(
                root, root_path, hashes, version, tree if boundaries is not None else None
            )
            if any(rule.rule_id == JUNCTION_RULE and rule.mode != "off" for rule in rules)
            else ()
        ),
        *(
            duplicate_no_connect_candidates(
                root, root_path, hashes, version, tree if boundaries is not None else None
            )
            if any(rule.rule_id == DUPLICATE_NC_RULE and rule.mode != "off" for rule in rules)
            else ()
        ),
        *(
            schematic_identity_collision_candidates(
                root, root_path, hashes, version, tree if boundaries is not None else None
            )
            if any(rule.rule_id == IDENTITY_RULE and rule.mode != "off" for rule in rules)
            else ()
        ),
        *conflicts,
        *geometry,
        *(
            label_anchor_collision_candidates(
                root, root_path, hashes, version, tree if boundaries is not None else None
            )
            if any(rule.rule_id == LABEL_COLLISION_RULE and rule.mode != "off" for rule in rules)
            else ()
        ),
        *(
            no_connect_label_candidates(
                root, root_path, hashes, version, tree if boundaries is not None else None
            )
            if any(rule.rule_id == NO_CONNECT_LABEL_RULE and rule.mode != "off" for rule in rules)
            else ()
        ),
        *(
            no_connect_wire_candidates(
                root, root_path, hashes, version, tree if boundaries is not None else None
            )
            if any(rule.rule_id == NO_CONNECT_RULE and rule.mode != "off" for rule in rules)
            else ()
        ),
        *(
            bus_entry_attachment_candidates(
                root, root_path, hashes, version, tree if boundaries is not None else None
            )
            if any(rule.rule_id == BUS_ENTRY_RULE and rule.mode != "off" for rule in rules)
            else ()
        ),
        *(
            wire_overlap_candidates(
                root, root_path, hashes, version, tree if boundaries is not None else None
            )
            if any(rule.rule_id == WIRE_OVERLAP_RULE and rule.mode != "off" for rule in rules)
            else ()
        ),
        *(
            label_interior_candidates(
                root, root_path, hashes, version, tree if boundaries is not None else None
            )
            if any(rule.rule_id == LABEL_INTERIOR_RULE and rule.mode != "off" for rule in rules)
            else ()
        ),
        *(
            sheet_pin_interior_candidates(
                root, root_path, project_directory, hashes, version, boundaries, issue, tree
            )
            if any(rule.rule_id == INTERIOR_RULE and rule.mode != "off" for rule in rules)
            else ()
        ),
        *duplicates,
        *hierarchical_label_candidates(
            root,
            root_path,
            project_directory,
            hashes,
            netlist_sha256,
            version,
            rules,
            boundaries,
            issue,
        ),
        *hierarchical_shape_candidates(
            root,
            root_path,
            project_directory,
            hashes,
            version,
            rules,
            boundaries,
            issue,
        ),
    )
