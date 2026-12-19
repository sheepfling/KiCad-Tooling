"""Review duplicate source identities among top-level schematic objects."""

from collections import defaultdict
from dataclasses import dataclass

from .schematic_geometry_models import VerifiedSchematicSourceTree
from .schematic_geometry_source import (
    schematic_nodes,
    schematic_root,
    schematic_scalar,
    source_tree_sha256,
)
from .schematic_geometry_types import SUPPORTED_SCHEMATIC_VERSION
from .schematic_source_tree import schematic_instance_bindings

_OBJECT_KINDS = (
    "wire",
    "bus",
    "junction",
    "no_connect",
    "label",
    "global_label",
    "hierarchical_label",
    "symbol",
    "sheet",
    "text",
)


@dataclass(frozen=True, slots=True)
class SchematicIdentityCollision:
    source: str
    source_sha256: str
    tree_sha256: str
    instance_path: str
    uuid: str
    object_kinds: tuple[str, ...]


def schematic_identity_collisions(
    tree: VerifiedSchematicSourceTree,
) -> tuple[SchematicIdentityCollision, ...]:
    """Find repeated top-level UUIDs within a source sheet, per occurrence."""
    digest = source_tree_sha256(tree.source_hashes)
    findings: list[SchematicIdentityCollision] = []
    for binding in schematic_instance_bindings(tree):
        document = schematic_root(tree.source_files_by_path[binding.source_path].contents)
        text, root = document.text, document.root
        if schematic_scalar(text, root, "version") != SUPPORTED_SCHEMATIC_VERSION:
            raise ValueError("Unsupported schematic format for identity review")
        groups: dict[str, list[str]] = defaultdict(list)
        for kind in _OBJECT_KINDS:
            for node in schematic_nodes(text, root, kind):
                uuid = schematic_scalar(text, node, "uuid")
                if not uuid:
                    raise ValueError("Schematic object has an empty UUID")
                groups[uuid].append(kind)
        for uuid, kinds in sorted(groups.items()):
            if len(kinds) > 1:
                findings.append(
                    SchematicIdentityCollision(
                        binding.source_path,
                        binding.source_sha256,
                        digest,
                        binding.sheet_instance_path,
                        uuid,
                        tuple(sorted(kinds)),
                    )
                )
    return tuple(findings)
