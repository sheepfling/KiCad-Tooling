"""Compare supported Gerber copper connectivity with IPC-D-356 terminals."""

from __future__ import annotations

from collections import defaultdict
from collections.abc import Iterable
from pathlib import Path
from typing import Literal

from .fabrication_evidence_capture import (
    CapturedFabricationInputs,
    capture_fabrication_inputs,
)
from .release_fabrication_copper_geometry import (
    CopperGerber,
    CopperPrimitive,
    CopperRegion,
    CopperShape,
    GerberInputError,
    Point2,
    copper_shape_bounds,
    copper_shapes_touch,
    parse_copper_gerber,
    point_within_pad_flash,
    validate_plated_terminals,
)
from .release_fabrication_copper_identity import gerber_identity
from .release_fabrication_copper_models import (
    FabricationCopperFinding,
    FabricationCopperReview,
)
from .release_ipcd356 import IPCD356Record, parse_ipcd356

SUPPORTED_KICAD_VERSIONS = frozenset({"10.0.0", "10.0.5"})
_D356_TOLERANCE_NM = 1_270
_CELL_SIZE2 = 2_000_000
_MAX_CELLS_PER_PRIMITIVE = 4_096


def review_fabrication_copper_connectivity(
    gerber_paths: Iterable[Path],
    d356_path: Path,
    *,
    kicad_version: str,
    coordinate_origin: Literal["absolute", "plot"],
    expected_copper_layer_count: int,
    assembly_variant: str | None = None,
    _captured: CapturedFabricationInputs | None = None,
) -> FabricationCopperReview:
    """Review supported X2 copper geometry against netlist terminals.

    The profile supports circular pad/stroke primitives, axis-aligned
    rectangular pad flashes, bounded linear regions, and simple arc-contoured
    regions. Unsupported geometry, clear polarity, and unsupported layer
    transitions return REVIEW.
    """
    if kicad_version not in SUPPORTED_KICAD_VERSIONS:
        return _unsupported(kicad_version, coordinate_origin, "unvalidated KiCad parser profile")
    if coordinate_origin != "absolute":
        return _unsupported(
            kicad_version, coordinate_origin, "Gerber and IPC-D-356 origins are not both absolute"
        )
    if assembly_variant is not None:
        return _unsupported(
            kicad_version,
            coordinate_origin,
            "KiCad 10 IPC-D-356 export does not select assembly variants",
        )
    if expected_copper_layer_count < 1:
        return _unsupported(kicad_version, coordinate_origin, "project selects no copper layers")

    try:
        captured = _captured or capture_fabrication_inputs(d356_path, gerber_paths)
        if captured.d356 is None:
            raise ValueError("IPC-D-356 source was not captured")
        copper_files = tuple(
            file
            for file in captured.gerbers
            if gerber_identity(file.path, content=file.content).is_copper
        )
        if len(copper_files) != expected_copper_layer_count:
            raise GerberInputError(
                "The exported copper layer count differs from the project export settings"
            )
        layers = tuple(
            parse_copper_gerber(file.path, content=file.content) for file in copper_files
        )
        ordered_layers = tuple(sorted(layers, key=lambda layer: layer.layer_index))
        _validate_layer_stack(ordered_layers, expected_copper_layer_count)
        records = parse_ipcd356(captured.d356.path, content=captured.d356.content)
        terminals = validate_plated_terminals(records)
    except (OSError, UnicodeError, ValueError) as exc:
        return _unsupported(kicad_version, coordinate_origin, str(exc))

    captured.assert_unchanged()

    primitives = tuple(primitive for layer in ordered_layers for primitive in layer.primitives)
    regions = tuple(region for layer in ordered_layers for region in layer.regions)
    shapes: tuple[CopperShape, ...] = (*primitives, *regions)
    if not shapes:
        return _unsupported(
            kicad_version, coordinate_origin, "the selected copper files contain no primitives"
        )

    groups = _DisjointSet(len(shapes))
    index = _SpatialIndex(shapes)
    cross_net: dict[tuple[str, str, str], None] = {}
    uncertain_arc_contact = False
    for primitive_id, primitive in enumerate(shapes):
        for other_id in index.candidates_for(primitive):
            other = shapes[other_id]
            if other.layer_index != primitive.layer_index:
                continue
            contact = copper_shapes_touch(primitive, other)
            if contact is None:
                uncertain_arc_contact = True
                continue
            if not contact:
                continue
            if other.net == primitive.net:
                groups.union(primitive_id, other_id)
            else:
                nets = tuple(sorted((other.net, primitive.net)))
                cross_net[(primitive.layer, nets[0], nets[1])] = None
        index.insert(primitive_id)

    if uncertain_arc_contact:
        captured.assert_unchanged()
        return _unsupported(
            kicad_version,
            coordinate_origin,
            "a circular arc may contact a copper region or its chord error overlaps a contact boundary",
        )

    findings: list[FabricationCopperFinding] = [
        FabricationCopperFinding(
            code="CROSS_NET_COPPER_CONTACT",
            location=f"{layer} copper",
            message=f"Exported copper geometry for {first} contacts geometry for {second}.",
            nets=(first, second),
            layers=(layer,),
        )
        for layer, first, second in sorted(cross_net)
    ]

    layer_names = tuple(layer.layer for layer in ordered_layers)
    unknown_transition_nets: set[str] = set()
    for terminal in terminals:
        if terminal.point_nm is None or terminal.net is None:
            continue
        matches = _matching_pad_ids(index, shapes, terminal, None)
        if not matches:
            found_nets = _nearby_pad_nets(index, shapes, terminal)
            findings.append(
                FabricationCopperFinding(
                    code="MISSING_TERMINAL_COPPER",
                    location=_point_text(terminal.point_nm),
                    message=(
                        f"IPC-D-356 terminal on {terminal.net} has no matching X2 pad flash"
                        + (f"; nearby pad net(s): {', '.join(found_nets)}." if found_nets else ".")
                    ),
                    nets=(terminal.net, *found_nets),
                )
            )
            continue
        if _is_plated_terminal(terminal):
            by_layer = {
                layer.layer_index: _matching_pad_ids(index, shapes, terminal, layer.layer_index)
                for layer in ordered_layers
            }
            if any(not values for values in by_layer.values()):
                unknown_transition_nets.add(terminal.net)
                present = tuple(
                    layer.layer for layer in ordered_layers if by_layer[layer.layer_index]
                )
                findings.append(
                    FabricationCopperFinding(
                        code="UNSUPPORTED_EVIDENCE",
                        location=_point_text(terminal.point_nm),
                        message=(
                            "A plated D356 terminal does not have a supported pad flash on every "
                            "selected copper layer; blind or buried via spans need explicit evidence."
                        ),
                        nets=(terminal.net,),
                        layers=present,
                    )
                )
            else:
                first_id = next(iter(by_layer[ordered_layers[0].layer_index]))
                for layer in ordered_layers[1:]:
                    for primitive_id in by_layer[layer.layer_index]:
                        groups.union(first_id, primitive_id)

    primitive_ids_by_net: dict[str, list[int]] = defaultdict(list)
    layers_by_net: dict[str, set[str]] = defaultdict(set)
    expected_nets = {terminal.net for terminal in terminals if terminal.net is not None}
    for primitive_id, primitive in enumerate(shapes):
        primitive_ids_by_net[primitive.net].append(primitive_id)
        layers_by_net[primitive.net].add(primitive.layer)
    for net in sorted(set(primitive_ids_by_net) - expected_nets):
        findings.append(
            FabricationCopperFinding(
                code="UNLISTED_COPPER_NET",
                location=f"net {net}",
                message=f"Gerber copper net {net} has no corresponding IPC-D-356 terminal.",
                nets=(net,),
                layers=tuple(sorted(layers_by_net[net])),
            )
        )
    for net, primitive_ids in sorted(primitive_ids_by_net.items()):
        roots = {groups.find(primitive_id) for primitive_id in primitive_ids}
        if len(roots) > 1 and net not in unknown_transition_nets:
            findings.append(
                FabricationCopperFinding(
                    code="OPEN_NET_COMPONENTS",
                    location=f"net {net}",
                    message=(
                        f"IPC-D-356 net {net} has {len(roots)} disconnected exported copper "
                        "components, including any components without a listed terminal."
                    ),
                    nets=(net,),
                    layers=tuple(sorted(layers_by_net[net])),
                )
            )

    findings = _unique_findings(findings)
    captured.assert_unchanged()
    has_rectangular_pad_flashes = any(
        region.is_pad_flash and region.pad_flash_shape == "rectangle" for region in regions
    )
    has_obround_pad_flashes = any(
        region.is_pad_flash and region.pad_flash_shape == "obround" for region in regions
    )
    has_bounded_regions = any(not region.is_pad_flash for region in regions)
    if has_obround_pad_flashes:
        if has_rectangular_pad_flashes and has_bounded_regions:
            scope = (
                "positive_x2_circular_primitives_and_rectangular_and_obround_pad_flashes_"
                "and_bounded_regions"
            )
        elif has_rectangular_pad_flashes:
            scope = "positive_x2_circular_primitives_and_rectangular_and_obround_pad_flashes"
        elif has_bounded_regions:
            scope = (
                "positive_x2_circular_primitives_and_obround_pad_flashes_and_bounded_regions"
            )
        else:
            scope = "positive_x2_circular_primitives_and_obround_pad_flashes"
    elif has_rectangular_pad_flashes:
        scope = (
            "positive_x2_circular_primitives_and_rectangular_pad_flashes_and_bounded_regions"
            if has_bounded_regions
            else "positive_x2_circular_primitives_and_rectangular_pad_flashes"
        )
    elif any(region.boundary_error2 for region in regions):
        scope = "positive_x2_circular_primitives_and_bounded_arc_regions"
    else:
        scope = "positive_x2_circular_primitives_and_single_contour_linear_regions"
    return FabricationCopperReview(
        status="REVIEW" if findings else "MATCHED",
        kicad_version=kicad_version,
        coordinate_origin=coordinate_origin,
        scope=scope,
        layer_names=layer_names,
        terminal_count=len(terminals),
        primitive_count=len(primitives),
        region_count=len(regions),
        findings=tuple(findings),
    )


def review_captured_fabrication_copper_connectivity(
    evidence: CapturedFabricationInputs,
    *,
    kicad_version: str,
    coordinate_origin: Literal["absolute", "plot"],
    expected_copper_layer_count: int,
    assembly_variant: str | None = None,
) -> FabricationCopperReview:
    """Review the exact Gerber and IPC-D-356 bytes held by one capture."""
    if evidence.d356 is None:
        return _unsupported(kicad_version, coordinate_origin, "IPC-D-356 source was not captured")
    return review_fabrication_copper_connectivity(
        (file.path for file in evidence.gerbers),
        evidence.d356.path,
        kicad_version=kicad_version,
        coordinate_origin=coordinate_origin,
        expected_copper_layer_count=expected_copper_layer_count,
        assembly_variant=assembly_variant,
        _captured=evidence,
    )


def _validate_layer_stack(layers: tuple[CopperGerber, ...], expected_count: int) -> None:
    indexes = tuple(layer.layer_index for layer in layers)
    if indexes != tuple(range(1, expected_count + 1)):
        raise GerberInputError("Copper Gerber layer indexes are missing, duplicated, or reordered")
    for position, layer in enumerate(layers):
        if position == 0 and layer.layer != "F.Cu":
            raise GerberInputError("The first selected copper layer is not KiCad F.Cu")
        if position == expected_count - 1 and expected_count > 1 and layer.layer != "B.Cu":
            raise GerberInputError("The last selected copper layer is not KiCad B.Cu")
        if 0 < position < expected_count - 1 and layer.layer != f"In{position}.Cu":
            raise GerberInputError("An inner copper Gerber layer is missing or out of order")


def _matching_pad_ids(
    index: _SpatialIndex,
    primitives: tuple[CopperPrimitive | CopperRegion, ...],
    terminal: IPCD356Record,
    layer_index: int | None,
) -> tuple[int, ...]:
    if terminal.point_nm is None or terminal.net is None:
        return ()
    center2 = (terminal.point_nm[0] * 2, terminal.point_nm[1] * 2)
    tolerance2 = _D356_TOLERANCE_NM * 2
    matched: list[int] = []
    for primitive_id in index.candidates_at_point(center2, tolerance2):
        primitive = primitives[primitive_id]
        if (
            primitive.is_pad_flash
            and primitive.net == terminal.net
            and (layer_index is None or primitive.layer_index == layer_index)
            and point_within_pad_flash(center2, primitive, tolerance2)
        ):
            matched.append(primitive_id)
    return tuple(matched)


def _nearby_pad_nets(
    index: _SpatialIndex,
    primitives: tuple[CopperPrimitive | CopperRegion, ...],
    terminal: IPCD356Record,
) -> tuple[str, ...]:
    if terminal.point_nm is None:
        return ()
    center2 = (terminal.point_nm[0] * 2, terminal.point_nm[1] * 2)
    tolerance2 = _D356_TOLERANCE_NM * 2
    return tuple(
        sorted(
            {
                primitive.net
                for primitive_id in index.candidates_at_point(center2, tolerance2)
                if (primitive := primitives[primitive_id]).is_pad_flash
                and point_within_pad_flash(center2, primitive, tolerance2)
            }
        )
    )


def _is_plated_terminal(terminal: IPCD356Record) -> bool:
    return terminal.code == "317" or (
        terminal.code == "327" and terminal.drill_diameter_nm is not None
    )


def _point_text(point_nm: tuple[int, int]) -> str:
    def axis(value: int) -> str:
        sign = "-" if value < 0 else ""
        whole, fraction = divmod(abs(value), 1_000_000)
        return f"{sign}{whole}.{fraction:06d}"

    return f"({axis(point_nm[0])}, {axis(point_nm[1])}) mm"


def _unique_findings(
    findings: Iterable[FabricationCopperFinding],
) -> list[FabricationCopperFinding]:
    unique: dict[
        tuple[str, str, tuple[str, ...], tuple[str, ...], str], FabricationCopperFinding
    ] = {}
    for finding in findings:
        key = (finding.code, finding.location, finding.nets, finding.layers, finding.message)
        unique[key] = finding
    return [unique[key] for key in sorted(unique, key=str)]


def _unsupported(
    kicad_version: str, coordinate_origin: Literal["absolute", "plot"], message: str
) -> FabricationCopperReview:
    return FabricationCopperReview(
        status="REVIEW",
        kicad_version=kicad_version,
        coordinate_origin=coordinate_origin,
        findings=(
            FabricationCopperFinding(
                code="UNSUPPORTED_EVIDENCE",
                location="fabrication outputs",
                message=message,
            ),
        ),
    )


class _DisjointSet:
    def __init__(self, count: int) -> None:
        self.parent = list(range(count))
        self.rank = [0] * count

    def find(self, item: int) -> int:
        parent = self.parent[item]
        if parent != item:
            self.parent[item] = self.find(parent)
        return self.parent[item]

    def union(self, first: int, second: int) -> None:
        a, b = self.find(first), self.find(second)
        if a == b:
            return
        if self.rank[a] < self.rank[b]:
            a, b = b, a
        self.parent[b] = a
        if self.rank[a] == self.rank[b]:
            self.rank[a] += 1


class _SpatialIndex:
    def __init__(self, primitives: tuple[CopperShape, ...]) -> None:
        self.primitives = primitives
        self.cells: dict[tuple[int, int], list[int]] = defaultdict(list)
        self.large: list[int] = []
        self.inserted_count = 0

    def candidates_for(self, primitive: CopperShape) -> tuple[int, ...]:
        cells = self._cells_for_bounds(copper_shape_bounds(primitive))
        if cells is None:
            return tuple(range(self.inserted_count))
        candidates = set(self.large)
        for cell in cells:
            candidates.update(self.cells.get(cell, ()))
        return tuple(sorted(candidates))

    def insert(self, primitive_id: int) -> None:
        cells = self._cells_for_bounds(copper_shape_bounds(self.primitives[primitive_id]))
        self.inserted_count += 1
        if cells is None:
            self.large.append(primitive_id)
            return
        for cell in cells:
            self.cells[cell].append(primitive_id)

    def candidates_at_point(self, point2: Point2, tolerance2: int) -> tuple[int, ...]:
        cells = self._cells_for_bounds(
            (
                point2[0] - tolerance2,
                point2[1] - tolerance2,
                point2[0] + tolerance2,
                point2[1] + tolerance2,
            )
        )
        candidates = set(self.large)
        if cells is None:
            candidates.update(range(len(self.primitives)))
        else:
            for cell in cells:
                candidates.update(self.cells.get(cell, ()))
        return tuple(sorted(candidates))

    @staticmethod
    def _cells_for_bounds(
        bounds: tuple[int, int, int, int],
    ) -> tuple[tuple[int, int], ...] | None:
        min_x, min_y, max_x, max_y = bounds
        min_cell_x, max_cell_x = min_x // _CELL_SIZE2, max_x // _CELL_SIZE2
        min_cell_y, max_cell_y = min_y // _CELL_SIZE2, max_y // _CELL_SIZE2
        count = (max_cell_x - min_cell_x + 1) * (max_cell_y - min_cell_y + 1)
        if count > _MAX_CELLS_PER_PRIMITIVE:
            return None
        return tuple(
            (cell_x, cell_y)
            for cell_x in range(min_cell_x, max_cell_x + 1)
            for cell_y in range(min_cell_y, max_cell_y + 1)
        )
