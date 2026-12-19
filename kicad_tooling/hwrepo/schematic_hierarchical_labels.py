"""Compare parent sheet pins with child hierarchical labels by exact spelling."""

from dataclasses import dataclass
from pathlib import Path

from .kicad_sexpr import SExprSpan, sexpr_atoms
from .schematic_geometry_models import VerifiedSchematicSourceTree
from .schematic_geometry_source import (
    SchematicSourceDocument,
    resolve_schematic_sheet_path,
    schematic_at,
    schematic_nodes,
    schematic_root,
    schematic_scalar,
    schematic_sheet_references,
    source_tree_sha256,
)
from .schematic_geometry_types import SUPPORTED_SCHEMATIC_VERSION
from .schematic_source_tree import schematic_instance_bindings, verified_schematic_sources
from .source_state_models import SourceHashInventory


@dataclass(frozen=True, slots=True)
class HierarchicalLabelAnchor:
    name: str
    uuid: str
    shape: str
    point: tuple[float, float]


@dataclass(frozen=True, slots=True)
class HierarchicalLabelMismatch:
    parent: str
    parent_sha256: str
    child: str
    child_sha256: str
    tree_sha256: str
    sheet_instance_path: str
    sheet_uuid: str
    parent_only: tuple[str, ...]
    child_only: tuple[str, ...]
    parent_anchors: tuple[HierarchicalLabelAnchor, ...]
    child_anchors: tuple[HierarchicalLabelAnchor, ...]


@dataclass(frozen=True, slots=True)
class HierarchicalShapeMismatch:
    boundary: HierarchicalLabelMismatch
    name: str
    parent: tuple[HierarchicalLabelAnchor, ...]
    child: tuple[HierarchicalLabelAnchor, ...]


@dataclass(frozen=True, slots=True)
class HierarchicalBoundary:
    interface: HierarchicalLabelMismatch
    parents: tuple[HierarchicalLabelAnchor, ...]
    children: tuple[HierarchicalLabelAnchor, ...]


def _document(source: bytes) -> SchematicSourceDocument:
    document = schematic_root(source)
    if schematic_scalar(document.text, document.root, "version") != SUPPORTED_SCHEMATIC_VERSION:
        raise ValueError("Unsupported schematic format for hierarchical label review")
    return document


def _anchors(
    text: str, nodes: tuple[SExprSpan, ...], *, sheet_pin: bool
) -> tuple[HierarchicalLabelAnchor, ...]:
    anchors: list[HierarchicalLabelAnchor] = []
    seen: set[str] = set()
    for node in nodes:
        atoms = sexpr_atoms(text, node)
        if len(atoms) < 2 or not atoms[1]:
            raise ValueError("Malformed hierarchical interface name")
        uuid = schematic_scalar(text, node, "uuid")
        if not uuid or uuid in seen:
            raise ValueError("Missing or duplicate hierarchical interface UUID")
        shapes = schematic_nodes(text, node, "shape")
        shape = (
            (atoms[2] if len(atoms) >= 3 else "")
            if sheet_pin
            else (schematic_scalar(text, node, "shape") if len(shapes) == 1 else "")
        )
        seen.add(uuid)
        x, y, _angle = schematic_at(text, node, angle_required=True)
        anchors.append(HierarchicalLabelAnchor(atoms[1], uuid, shape, (x, y)))
    return tuple(sorted(anchors, key=lambda item: (item.name, item.uuid)))


def hierarchical_label_mismatches(
    root: Path,
    root_path: str,
    project_directory: str,
    source_hashes: SourceHashInventory,
) -> tuple[HierarchicalLabelMismatch, ...]:
    return label_mismatches_from_boundaries(
        hierarchical_boundaries(root, root_path, project_directory, source_hashes)
    )


def label_mismatches_from_boundaries(
    boundaries: tuple[HierarchicalBoundary, ...],
) -> tuple[HierarchicalLabelMismatch, ...]:
    return tuple(
        item.interface
        for item in boundaries
        if item.interface.parent_only or item.interface.child_only
    )


def hierarchical_shape_mismatches(
    root: Path,
    root_path: str,
    project_directory: str,
    source_hashes: SourceHashInventory,
) -> tuple[HierarchicalShapeMismatch, ...]:
    """Compare declared shapes only for names present on both sides."""
    return shape_mismatches_from_boundaries(
        hierarchical_boundaries(root, root_path, project_directory, source_hashes)
    )


def shape_mismatches_from_boundaries(
    boundaries: tuple[HierarchicalBoundary, ...],
) -> tuple[HierarchicalShapeMismatch, ...]:
    findings: list[HierarchicalShapeMismatch] = []
    for item in boundaries:
        boundary, parents, children = item.interface, item.parents, item.children
        if any(
            item.shape not in {"input", "output", "bidirectional", "tri_state", "passive"}
            for item in (*parents, *children)
        ):
            raise ValueError("Unsupported hierarchical interface shape")
        for name in sorted({item.name for item in parents} & {item.name for item in children}):
            parent = tuple(item for item in parents if item.name == name)
            child = tuple(item for item in children if item.name == name)
            if {item.shape for item in parent} != {item.shape for item in child}:
                findings.append(HierarchicalShapeMismatch(boundary, name, parent, child))
    return tuple(findings)


def hierarchical_boundaries(
    root: Path,
    root_path: str,
    project_directory: str,
    source_hashes: SourceHashInventory,
) -> tuple[HierarchicalBoundary, ...]:
    """Compare direct parent/child boundaries, preserving reused sheet occurrences."""
    tree = verified_schematic_sources(root, root_path, project_directory, source_hashes)
    return hierarchical_boundaries_from_tree(tree)


def hierarchical_boundaries_from_tree(
    tree: VerifiedSchematicSourceTree,
) -> tuple[HierarchicalBoundary, ...]:
    """Use retained, verified source bytes for every hierarchy occurrence."""
    project_directory = tree.project_directory
    files = tree.source_files_by_path
    tree_hash = source_tree_sha256(tree.source_hashes)
    findings: list[HierarchicalBoundary] = []
    parsed: dict[str, SchematicSourceDocument] = {}
    for binding in schematic_instance_bindings(tree):
        parent = files[binding.source_path]
        if binding.source_path not in parsed:
            parsed[binding.source_path] = _document(parent.contents)
        document = parsed[binding.source_path]
        sheets = schematic_nodes(document.text, document.root, "sheet")
        sheets_by_uuid = {schematic_scalar(document.text, sheet, "uuid"): sheet for sheet in sheets}
        for reference in schematic_sheet_references(parent.contents):
            sheet = sheets_by_uuid[reference.uuid]
            child_path = resolve_schematic_sheet_path(
                binding.source_path, project_directory, reference.file
            )
            child = files[child_path]
            if child_path not in parsed:
                parsed[child_path] = _document(child.contents)
            child_document = parsed[child_path]
            pin_anchors = _anchors(
                document.text, schematic_nodes(document.text, sheet, "pin"), sheet_pin=True
            )
            label_anchors = _anchors(
                child_document.text,
                schematic_nodes(child_document.text, child_document.root, "hierarchical_label"),
                sheet_pin=False,
            )
            pins = frozenset(anchor.name for anchor in pin_anchors)
            labels = frozenset(anchor.name for anchor in label_anchors)
            findings.append(
                HierarchicalBoundary(
                    HierarchicalLabelMismatch(
                        binding.source_path,
                        parent.source_sha256,
                        child_path,
                        child.source_sha256,
                        tree_hash,
                        f"{binding.sheet_instance_path}/{reference.uuid}",
                        reference.uuid,
                        tuple(sorted(pins - labels)),
                        tuple(sorted(labels - pins)),
                        tuple(anchor for anchor in pin_anchors if anchor.name not in labels),
                        tuple(anchor for anchor in label_anchors if anchor.name not in pins),
                    ),
                    pin_anchors,
                    label_anchors,
                )
            )
    return tuple(sorted(findings, key=lambda item: item.interface.sheet_instance_path))


@dataclass(frozen=True, slots=True)
class HierarchicalDuplicatePin:
    boundary: HierarchicalLabelMismatch
    name: str
    pins: tuple[HierarchicalLabelAnchor, ...]


def duplicate_sheet_pin_names(
    boundaries: tuple[HierarchicalBoundary, ...],
) -> tuple[HierarchicalDuplicatePin, ...]:
    """Find repeated exact parent pin names within a single sheet symbol."""
    findings: list[HierarchicalDuplicatePin] = []
    for boundary in boundaries:
        by_name: dict[str, list[HierarchicalLabelAnchor]] = {}
        for pin in boundary.parents:
            by_name.setdefault(pin.name, []).append(pin)
        for name, pins in sorted(by_name.items()):
            if len(pins) > 1:
                findings.append(HierarchicalDuplicatePin(boundary.interface, name, tuple(pins)))
    return tuple(findings)


@dataclass(frozen=True, slots=True)
class HierarchicalConflictingLabels:
    boundary: HierarchicalLabelMismatch
    name: str
    labels: tuple[HierarchicalLabelAnchor, ...]


def conflicting_hierarchical_labels(
    boundaries: tuple[HierarchicalBoundary, ...],
) -> tuple[HierarchicalConflictingLabels, ...]:
    """Review repeated child labels with different declared shapes."""
    findings: list[HierarchicalConflictingLabels] = []
    for boundary in boundaries:
        groups: dict[str, list[HierarchicalLabelAnchor]] = {}
        for label in boundary.children:
            groups.setdefault(label.name, []).append(label)
        for name, labels in sorted(groups.items()):
            if len({label.shape for label in labels}) > 1:
                if any(
                    label.shape not in {"input", "output", "bidirectional", "tri_state", "passive"}
                    for label in labels
                ):
                    raise ValueError("Unsupported hierarchical interface shape")
                findings.append(
                    HierarchicalConflictingLabels(boundary.interface, name, tuple(labels))
                )
    return tuple(findings)
