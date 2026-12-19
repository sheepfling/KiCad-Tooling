"""Review different label names sharing an exact source anchor."""

from collections import defaultdict
from dataclasses import dataclass

from .schematic_geometry_models import VerifiedSchematicSourceTree
from .schematic_geometry_source import schematic_root, schematic_scalar, source_tree_sha256
from .schematic_geometry_types import SUPPORTED_SCHEMATIC_VERSION, LabelAnchor
from .schematic_source_tree import schematic_instance_bindings
from .schematic_wire_geometry import label_anchors


@dataclass(frozen=True, slots=True)
class LabelAnchorCollision:
    source: str
    source_sha256: str
    tree_sha256: str
    instance_path: str
    point: tuple[float, float]
    labels: tuple[LabelAnchor, ...]


def label_anchor_collisions(tree: VerifiedSchematicSourceTree) -> tuple[LabelAnchorCollision, ...]:
    """Find differently named labels at identical coordinates on one sheet."""
    digest = source_tree_sha256(tree.source_hashes)
    findings: list[LabelAnchorCollision] = []
    for binding in schematic_instance_bindings(tree):
        document = schematic_root(tree.source_files_by_path[binding.source_path].contents)
        if schematic_scalar(document.text, document.root, "version") != SUPPORTED_SCHEMATIC_VERSION:
            raise ValueError("Unsupported schematic format for label anchor review")
        labels = label_anchors(document.text, document.root)
        if labels.unsupported_reasons:
            raise ValueError("Unsupported label anchor geometry")
        groups: dict[tuple[float, float], list[LabelAnchor]] = defaultdict(list)
        for label in labels.labels:
            groups[label.point].append(label)
        for point, contacts in sorted(groups.items()):
            if len({label.text for label in contacts}) < 2:
                continue
            findings.append(
                LabelAnchorCollision(
                    binding.source_path,
                    binding.source_sha256,
                    digest,
                    binding.sheet_instance_path,
                    point,
                    tuple(sorted(contacts, key=lambda item: item.uuid)),
                )
            )
    return tuple(findings)
