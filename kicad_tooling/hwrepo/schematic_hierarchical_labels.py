"""Compare parent sheet pins with child hierarchical labels by exact spelling."""

from dataclasses import dataclass
from pathlib import Path

from .kicad_sexpr import SExprSpan, sexpr_atoms
from .schematic_geometry_source import (
    SchematicSourceDocument,
    resolve_schematic_sheet_path,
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


def _document(source: bytes) -> SchematicSourceDocument:
    document = schematic_root(source)
    if schematic_scalar(document.text, document.root, "version") != SUPPORTED_SCHEMATIC_VERSION:
        raise ValueError("Unsupported schematic format for hierarchical label review")
    return document


def _anchors(text: str, nodes: tuple[SExprSpan, ...]) -> tuple[HierarchicalLabelAnchor, ...]:
    anchors: list[HierarchicalLabelAnchor] = []
    seen: set[str] = set()
    for node in nodes:
        atoms = sexpr_atoms(text, node)
        if len(atoms) < 2 or not atoms[1]:
            raise ValueError("Malformed hierarchical interface name")
        uuid = schematic_scalar(text, node, "uuid")
        if not uuid or uuid in seen:
            raise ValueError("Missing or duplicate hierarchical interface UUID")
        seen.add(uuid)
        anchors.append(HierarchicalLabelAnchor(atoms[1], uuid))
    return tuple(sorted(anchors, key=lambda item: (item.name, item.uuid)))


def hierarchical_label_mismatches(
    root: Path,
    root_path: str,
    project_directory: str,
    source_hashes: SourceHashInventory,
) -> tuple[HierarchicalLabelMismatch, ...]:
    """Compare direct parent/child boundaries, preserving reused sheet occurrences."""
    tree = verified_schematic_sources(root, root_path, project_directory, source_hashes)
    files = tree.source_files_by_path
    tree_hash = source_tree_sha256(tree.source_hashes)
    findings: list[HierarchicalLabelMismatch] = []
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
            pin_anchors = _anchors(document.text, schematic_nodes(document.text, sheet, "pin"))
            label_anchors = _anchors(
                child_document.text,
                schematic_nodes(child_document.text, child_document.root, "hierarchical_label"),
            )
            pins = frozenset(anchor.name for anchor in pin_anchors)
            labels = frozenset(anchor.name for anchor in label_anchors)
            if pins != labels:
                findings.append(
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
                    )
                )
    return tuple(sorted(findings, key=lambda item: item.sheet_instance_path))
