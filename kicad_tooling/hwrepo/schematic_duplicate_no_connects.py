"""Review repeated no-connect markers at one source position."""

from collections import defaultdict
from dataclasses import dataclass

from .kicad_sexpr import sexpr_atoms
from .schematic_geometry_models import VerifiedSchematicSourceTree
from .schematic_geometry_source import (
    schematic_at,
    schematic_nodes,
    schematic_root,
    schematic_scalar,
    source_tree_sha256,
)
from .schematic_geometry_types import SUPPORTED_SCHEMATIC_VERSION
from .schematic_source_tree import schematic_instance_bindings


@dataclass(frozen=True, slots=True)
class DuplicateNoConnect:
    source: str
    source_sha256: str
    tree_sha256: str
    instance_path: str
    point: tuple[float, float]
    uuids: tuple[str, ...]


def duplicate_no_connects(tree: VerifiedSchematicSourceTree) -> tuple[DuplicateNoConnect, ...]:
    """Group distinct marker identities at exactly the same source coordinate."""
    digest = source_tree_sha256(tree.source_hashes)
    findings: list[DuplicateNoConnect] = []
    for binding in schematic_instance_bindings(tree):
        document = schematic_root(tree.source_files_by_path[binding.source_path].contents)
        text, root = document.text, document.root
        if schematic_scalar(text, root, "version") != SUPPORTED_SCHEMATIC_VERSION:
            raise ValueError("Unsupported schematic format for no-connect review")
        groups: dict[tuple[float, float], list[str]] = defaultdict(list)
        seen: set[str] = set()
        for marker in schematic_nodes(text, root, "no_connect"):
            x, y, _ = schematic_at(text, marker, angle_required=False)
            nodes = schematic_nodes(text, marker, "uuid")
            atoms = sexpr_atoms(text, nodes[0]) if len(nodes) == 1 else ()
            if len(atoms) != 2 or not atoms[1] or atoms[1] in seen:
                raise ValueError("No-connect markers require distinct UUIDs")
            seen.add(atoms[1])
            groups[(x, y)].append(atoms[1])
        for point, uuids in sorted(groups.items()):
            if len(uuids) > 1:
                findings.append(
                    DuplicateNoConnect(
                        binding.source_path,
                        binding.source_sha256,
                        digest,
                        binding.sheet_instance_path,
                        point,
                        tuple(sorted(uuids)),
                    )
                )
    return tuple(findings)
