"""Associate supported KiCad SVG sheets with hashed source instances."""

from __future__ import annotations

from collections import Counter
from dataclasses import dataclass
from pathlib import Path

from .findings_view_models import ReviewDrawingCapture
from .findings_view_svg import schematic_title_identity
from .model_primitives import Digest
from .schematic_geometry_models import SchematicGeometrySourceBinding
from .schematic_geometry_source import source_tree_sha256
from .schematic_source_tree import schematic_instance_bindings, verified_schematic_sources
from .source_state_models import SourceHashInventory

HIERARCHY_SVG_VERSION = "10.0.6"
ROOT_SVG_VERSIONS = frozenset({"10.0.0", "10.0.5"})


@dataclass(frozen=True, slots=True)
class SchematicDrawingBindingResult:
    """Named drawing, source-binding, tree-identity, and issue outputs."""

    drawings: tuple[ReviewDrawingCapture, ...]
    source_bindings: tuple[SchematicGeometrySourceBinding, ...]
    source_tree_sha256: Digest | None
    issues: tuple[str, ...]


def _bind_single_root_drawing(
    root: Path,
    primary: str,
    source_hashes: SourceHashInventory,
    drawings: tuple[ReviewDrawingCapture, ...],
) -> SchematicDrawingBindingResult:
    schematic = tuple(item for item in drawings if item.drawing.kind == "schematic")
    if len(schematic) != 1:
        return SchematicDrawingBindingResult(drawings, (), None, ())
    selected = schematic[0]
    drawing = selected.drawing
    if (
        not drawing.mapping_supported
        or Path(drawing.source_artifact).name != f"{Path(primary).stem}.svg"
    ):
        return SchematicDrawingBindingResult(drawings, (), None, ())
    try:
        project_directory = Path(primary).parent.as_posix()
        source_tree = verified_schematic_sources(root, primary, project_directory, source_hashes)
        bindings = schematic_instance_bindings(source_tree)
    except (OSError, ValueError) as exc:
        return SchematicDrawingBindingResult(
            drawings, (), None, (f"Schematic root instance could not be verified: {exc}",)
        )
    if (
        len(source_tree.source_files) != 1
        or len(bindings) != 1
        or bindings[0].source_path != primary
        or bindings[0].sheet_path != ()
        or bindings[0].source_sha256 != source_tree.source_hashes.get(primary)
    ):
        return SchematicDrawingBindingResult(drawings, (), None, ())
    binding = bindings[0]
    bound = drawing.model_copy(
        update={
            "sheet_instance_path": binding.sheet_instance_path,
            "sheet_path": (),
            "schematic_source": primary,
            "schematic_source_sha256": binding.source_sha256,
        }
    )
    return SchematicDrawingBindingResult(
        drawings=tuple(
            item.model_copy(update={"drawing": bound}) if item is selected else item
            for item in drawings
        ),
        source_bindings=(binding,),
        source_tree_sha256=source_tree_sha256(source_tree.source_hashes),
        issues=(),
    )


def bind_schematic_drawings(
    root: Path,
    primary: str,
    version: str,
    source_hashes: SourceHashInventory,
    drawings: tuple[ReviewDrawingCapture, ...],
) -> SchematicDrawingBindingResult:
    """Bind unique SVG sheet labels to exact source-tree UUID paths."""
    if version in ROOT_SVG_VERSIONS:
        return _bind_single_root_drawing(root, primary, source_hashes, drawings)
    if version != HIERARCHY_SVG_VERSION or not any(
        item.drawing.kind == "schematic" for item in drawings
    ):
        return SchematicDrawingBindingResult(drawings, (), None, ())
    try:
        project_directory = Path(primary).parent.as_posix()
        source_tree = verified_schematic_sources(root, primary, project_directory, source_hashes)
        bindings = schematic_instance_bindings(source_tree)
    except (OSError, ValueError) as exc:
        return SchematicDrawingBindingResult(
            drawings, (), None, (f"Schematic sheet instances could not be verified: {exc}",)
        )
    tree_hash = source_tree_sha256(source_tree.source_hashes)
    by_title: dict[tuple[tuple[str, ...], str], list[SchematicGeometrySourceBinding]] = {}
    for binding in bindings:
        key = binding.sheet_path, Path(binding.source_path).name
        by_title.setdefault(key, []).append(binding)
    used: set[str] = set()
    result: list[ReviewDrawingCapture] = []
    issues: list[str] = []
    identities = [
        schematic_title_identity(item.content)
        for item in drawings
        if item.drawing.kind == "schematic"
    ]
    title_counts = Counter(identity for identity in identities if identity is not None)
    for item in drawings:
        drawing = item.drawing
        if drawing.kind != "schematic":
            result.append(item)
            continue
        identity = schematic_title_identity(item.content)
        matches = () if identity is None else by_title.get(identity, ())
        if (
            not drawing.mapping_supported
            or identity is None
            or title_counts[identity] != 1
            or len(matches) != 1
            or matches[0].sheet_instance_path in used
        ):
            issues.append(
                f"Schematic SVG {drawing.source_artifact} has no unique verified sheet instance."
            )
            result.append(item)
            continue
        binding = matches[0]
        used.add(binding.sheet_instance_path)
        bound = drawing.model_copy(
            update={
                "sheet_instance_path": binding.sheet_instance_path,
                "sheet_path": binding.sheet_path,
                "schematic_source": binding.source_path,
                "schematic_source_sha256": binding.source_sha256,
            }
        )
        result.append(item.model_copy(update={"drawing": bound}))
    missing = {item.sheet_instance_path for item in bindings} - used
    if missing:
        issues.append(f"No uniquely bound SVG is available for {len(missing)} sheet instance(s).")
    return SchematicDrawingBindingResult(
        drawings=tuple(result),
        source_bindings=bindings,
        source_tree_sha256=tree_hash,
        issues=tuple(issues),
    )
