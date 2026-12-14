"""Parse a bounded positive-polarity KiCad X2 Gerber geometry subset."""

from __future__ import annotations

import re
from dataclasses import dataclass
from pathlib import Path
from typing import Literal, cast

from .release_fabrication_copper_aperture_macros import collect_aperture_macro_definitions
from .release_fabrication_copper_apertures import (
    PAD_APERTURE_FUNCTIONS,
    GerberAperture,
    pad_flash_region,
    parse_aperture_definition,
    point_within_pad_flash_region,
)
from .release_fabrication_copper_arcs import (
    GerberArc,
    arc_bounds,
    arc_polyline,
    arc_stroke_contact,
    arc_stroke_region_contact,
)
from .release_fabrication_copper_identity import decode_gerber_ascii, gerber_identity
from .release_fabrication_copper_region_arcs import append_region_arc
from .release_fabrication_copper_region_capture import capture_copper_region
from .release_fabrication_copper_regions import (
    CopperRegion,
    GerberInputError,
    Point2,
    point_segment_within,
    primitive_touches_region,
    regions_touch,
    segments_within,
)
from .release_ipcd356 import IPCD356Record

_COORDINATE = re.compile(r"^X([+-]?\d+)Y([+-]?\d+)D0?([123])\*?$")
_ARC_COORDINATE = re.compile(
    r"^X(?P<x>[+-]?\d+)Y(?P<y>[+-]?\d+)I(?P<i>[+-]?\d+)J(?P<j>[+-]?\d+)D0?1\*?$"
)
_APERTURE_SELECT = re.compile(r"^D(?P<code>\d+)\*?$")
_NET_ATTRIBUTE = re.compile(r"^%TO\.N,(?P<net>[^*]+)\*%$")
_APERTURE_ATTRIBUTE = re.compile(r"^%TA\.AperFunction,(?P<function>[^,*]+)(?:,[^*]*)?\*%$")


@dataclass(frozen=True)
class CopperPrimitive:
    """A circular flash, line, or bounded circularly stroked arc."""

    layer: str
    layer_index: int
    net: str
    aperture_function: str
    start2: Point2
    end2: Point2
    radius2: int
    is_flash: bool
    arc: GerberArc | None = None

    @property
    def is_pad_flash(self) -> bool:
        return self.is_flash and self.aperture_function in PAD_APERTURE_FUNCTIONS


CopperShape = CopperPrimitive | CopperRegion


@dataclass(frozen=True)
class CopperGerber:
    layer: str
    layer_index: int
    primitives: tuple[CopperPrimitive, ...]
    regions: tuple[CopperRegion, ...] = ()


def parse_copper_gerber(path: Path, *, content: bytes | None = None) -> CopperGerber:
    """Parse positive X2 circular geometry, supported pad flashes, and regions."""
    content = path.read_bytes() if content is None else content
    lines, macro_definitions = collect_aperture_macro_definitions(
        decode_gerber_ascii(content, path.name), path
    )
    identity = gerber_identity(path, content=content)
    if not identity.is_copper or identity.layer is None or identity.layer_index is None:
        raise GerberInputError(f"{path.name} is not an X2 copper Gerber")
    required = {
        "%TF.SameCoordinates,Original*%",
        "%TF.FilePolarity,Positive*%",
        "%FSLAX46Y46*%",
        "%MOMM*%",
    }
    if not required.issubset(lines):
        raise GerberInputError(f"{path.name} is outside the supported absolute metric X2 format")

    apertures: dict[int, GerberAperture] = {}
    pending_function: str | None = None
    active_aperture: int | None = None
    active_net: str | None = None
    current: Point2 | None = None
    primitives: list[CopperPrimitive] = []
    regions: list[CopperRegion] = []
    region_vertices: list[Point2] | None = None
    region_arc_edges: list[tuple[Point2, Point2]] = []
    region_net: str | None = None
    region_boundary_error2 = 0
    ended = False
    interpolation_mode: Literal["linear", "clockwise", "counterclockwise"] = "linear"
    multi_quadrant = False

    for line_number, line in enumerate(lines, start=1):
        if line.startswith(("G04", "%TF.", "%FS", "%MO")) or line in {"", "%LPD*%"}:
            continue
        if line in {"G01*", "G1*"}:
            interpolation_mode = "linear"
            continue
        if line == "G02*":
            interpolation_mode = "clockwise"
            continue
        if line == "G03*":
            interpolation_mode = "counterclockwise"
            continue
        if line == "G75*":
            multi_quadrant = True
            continue
        if line == "M02*":
            if region_vertices is not None:
                raise GerberInputError(f"{path.name}:{line_number} ends inside a copper region")
            ended = True
            continue
        if line == "G36*":
            if region_vertices is not None:
                raise GerberInputError(f"{path.name}:{line_number} nests a copper region")
            if not isinstance(active_net, str) or pending_function != "Conductor":
                raise GerberInputError(
                    f"{path.name}:{line_number} region lacks Conductor function or net attribution"
                )
            region_vertices = []
            region_arc_edges = []
            region_net = active_net
            region_boundary_error2 = 0
            current = None
            continue
        if line == "G37*":
            if region_vertices is None or region_net is None:
                raise GerberInputError(f"{path.name}:{line_number} closes no copper region")
            regions.append(
                capture_copper_region(
                    identity.layer,
                    identity.layer_index,
                    region_net,
                    region_vertices,
                    region_arc_edges,
                    region_boundary_error2,
                    path,
                    line_number,
                )
            )
            region_vertices = None
            region_arc_edges = []
            region_net = None
            region_boundary_error2 = 0
            current = None
            continue
        if line in {"%LPC*%", "%LPD*%"} and line != "%LPD*%":
            raise GerberInputError(f"{path.name}:{line_number} uses clear image polarity")
        if line.startswith("%LP"):
            if line != "%LPD*%":
                raise GerberInputError(f"{path.name}:{line_number} uses unsupported image polarity")
            continue
        function_match = _APERTURE_ATTRIBUTE.fullmatch(line)
        if function_match is not None:
            pending_function = cast(str, function_match.group("function"))
            continue
        aperture_match = parse_aperture_definition(
            line,
            function=pending_function,
            path=path,
            line_number=line_number,
            macro_definitions=macro_definitions,
        )
        if aperture_match is not None:
            if aperture_match.code in apertures:
                raise GerberInputError(
                    f"{path.name}:{line_number} repeats aperture D{aperture_match.code}"
                )
            apertures[aperture_match.code] = aperture_match
            pending_function = None
            continue
        net_match = _NET_ATTRIBUTE.fullmatch(line)
        if net_match is not None:
            if region_vertices is not None and net_match.group("net") != region_net:
                raise GerberInputError(
                    f"{path.name}:{line_number} changes net attribution inside a region"
                )
            active_net = str(net_match.group("net"))
            continue
        if line == "%TD*%":
            if region_vertices is not None:
                raise GerberInputError(
                    f"{path.name}:{line_number} clears attribution inside a region"
                )
            active_net = None
            pending_function = None
            continue

        arc_match = _ARC_COORDINATE.fullmatch(line)
        if arc_match is not None:
            if interpolation_mode == "linear":
                raise GerberInputError(
                    f"{path.name}:{line_number} uses circular coordinates outside arc mode"
                )
            if not multi_quadrant:
                raise GerberInputError(
                    f"{path.name}:{line_number} circular interpolation lacks G75 multi-quadrant mode"
                )
            if region_vertices is not None:
                if current is None or active_net != region_net or pending_function != "Conductor":
                    raise GerberInputError(
                        f"{path.name}:{line_number} has unsupported circular geometry inside a region"
                    )
                point, arc_error2 = append_region_arc(
                    cast(list[Point2], region_vertices),
                    current,
                    arc_match,
                    clockwise=interpolation_mode == "clockwise",
                    path=path,
                    line=line_number,
                    arc_edges=region_arc_edges,
                )
                region_boundary_error2 = max(region_boundary_error2, arc_error2)
                current = point
                continue
            if active_aperture is None:
                raise GerberInputError(
                    f"{path.name}:{line_number} draws without a supported aperture"
                )
            aperture = apertures.get(active_aperture)
            if aperture is None:
                raise GerberInputError(
                    f"{path.name}:{line_number} draws without a supported aperture"
                )
            if not isinstance(active_net, str):
                raise GerberInputError(f"{path.name}:{line_number} has no X2 net attribution")
            aperture_function = aperture.function
            if aperture.shape != "circle" or aperture_function != "Conductor" or current is None:
                raise GerberInputError(
                    f"{path.name}:{line_number} is not a supported circular conductor stroke"
                )
            diameter_nm = aperture.width_nm
            point = (int(arc_match.group("x")) * 2, int(arc_match.group("y")) * 2)
            arc = GerberArc(
                (
                    current[0] + int(arc_match.group("i")) * 2,
                    current[1] + int(arc_match.group("j")) * 2,
                ),
                clockwise=interpolation_mode == "clockwise",
            )
            arc_polyline(current, point, arc)
            primitives.append(
                CopperPrimitive(
                    identity.layer,
                    identity.layer_index,
                    active_net,
                    aperture_function,
                    current,
                    point,
                    diameter_nm,
                    False,
                    arc,
                )
            )
            current = point
            continue

        coordinate_match = _COORDINATE.fullmatch(line)
        if coordinate_match is not None:
            x2, y2 = int(coordinate_match.group(1)) * 2, int(coordinate_match.group(2)) * 2
            operation = int(coordinate_match.group(3))
            point = (x2, y2)
            if operation == 2:
                if region_vertices is not None:
                    if region_vertices:
                        raise GerberInputError(
                            f"{path.name}:{line_number} uses multiple contours in one region"
                        )
                    region_vertices.append(point)
                    current = point
                    continue
                current = point
                continue
            if operation == 1 and interpolation_mode != "linear":
                raise GerberInputError(
                    f"{path.name}:{line_number} has unsupported circular interpolation parameters"
                )
            if region_vertices is not None:
                if operation != 1 or current is None or active_net != region_net:
                    raise GerberInputError(
                        f"{path.name}:{line_number} has unsupported geometry inside a region"
                    )
                if pending_function != "Conductor":
                    raise GerberInputError(
                        f"{path.name}:{line_number} region lacks a Conductor aperture function"
                    )
                region_vertices.append(point)
                current = point
                continue
            if active_aperture is None:
                raise GerberInputError(
                    f"{path.name}:{line_number} draws without a supported aperture"
                )
            aperture = apertures.get(active_aperture)
            if aperture is None:
                raise GerberInputError(
                    f"{path.name}:{line_number} draws without a supported aperture"
                )
            if not isinstance(active_net, str):
                raise GerberInputError(f"{path.name}:{line_number} has no X2 net attribution")
            aperture_function = aperture.function
            diameter_nm = aperture.width_nm
            if operation == 1:
                if (
                    current is None
                    or aperture.shape != "circle"
                    or aperture_function != "Conductor"
                ):
                    raise GerberInputError(
                        f"{path.name}:{line_number} is not a supported conductor stroke"
                    )
                primitives.append(
                    CopperPrimitive(
                        identity.layer,
                        identity.layer_index,
                        active_net,
                        aperture_function,
                        current,
                        point,
                        diameter_nm,
                        False,
                    )
                )
            else:
                if aperture.shape in {"rectangle", "obround", "roundrect"}:
                    if aperture_function not in PAD_APERTURE_FUNCTIONS:
                        raise GerberInputError(
                            f"{path.name}:{line_number} uses unsupported non-circular pad flash "
                            f"function {aperture_function!r}"
                        )
                    regions.append(
                        pad_flash_region(
                            aperture,
                            layer=identity.layer,
                            layer_index=identity.layer_index,
                            net=active_net,
                            center2=point,
                            path=path,
                            line_number=line_number,
                        )
                    )
                    current = point
                    continue
                if aperture_function not in PAD_APERTURE_FUNCTIONS | {"Conductor"}:
                    raise GerberInputError(
                        f"{path.name}:{line_number} uses unsupported flash function "
                        f"{aperture_function!r}"
                    )
                primitives.append(
                    CopperPrimitive(
                        identity.layer,
                        identity.layer_index,
                        active_net,
                        aperture_function,
                        point,
                        point,
                        diameter_nm,
                        True,
                    )
                )
            current = point
            continue

        if line == "%TD.AperFunction*%":
            pending_function = None
            continue
        if line.startswith("D") and _APERTURE_SELECT.fullmatch(line) is not None:
            if region_vertices is not None:
                raise GerberInputError(
                    f"{path.name}:{line_number} selects an aperture inside a region"
                )
            selected = int(line[1:-1] if line.endswith("*") else line[1:])
            if selected < 10:
                raise GerberInputError(f"{path.name}:{line_number} has an unsupported D-code")
            active_aperture = selected
            continue
        if line.startswith(("%TF.", "%TO.P,")):
            continue
        raise GerberInputError(
            f"{path.name}:{line_number} uses unsupported Gerber command {line!r}"
        )

    if not ended:
        raise GerberInputError(f"{path.name} has no M02 end marker")
    return CopperGerber(identity.layer, identity.layer_index, tuple(primitives), tuple(regions))


def copper_shape_bounds(shape: CopperPrimitive | CopperRegion) -> tuple[int, int, int, int]:
    if isinstance(shape, CopperRegion):
        xs = tuple(point[0] for point in shape.vertices2)
        ys = tuple(point[1] for point in shape.vertices2)
        return min(xs), min(ys), max(xs), max(ys)
    if shape.arc is not None:
        return arc_bounds(shape.start2, shape.end2, shape.arc, shape.radius2)
    return (
        min(shape.start2[0], shape.end2[0]) - shape.radius2,
        min(shape.start2[1], shape.end2[1]) - shape.radius2,
        max(shape.start2[0], shape.end2[0]) + shape.radius2,
        max(shape.start2[1], shape.end2[1]) + shape.radius2,
    )


def copper_shapes_touch(
    first: CopperPrimitive | CopperRegion, second: CopperPrimitive | CopperRegion
) -> bool | None:
    if isinstance(first, CopperRegion):
        if isinstance(second, CopperPrimitive) and second.arc is not None:
            return arc_stroke_region_contact(
                second.start2, second.end2, second.arc, second.radius2, first
            )
        return (
            regions_touch(first, second)
            if isinstance(second, CopperRegion)
            else primitive_touches_region(second, first)
        )
    if isinstance(second, CopperRegion):
        if first.arc is not None:
            return arc_stroke_region_contact(
                first.start2, first.end2, first.arc, first.radius2, second
            )
        return primitive_touches_region(first, second)
    if first.arc is not None or second.arc is not None:
        try:
            return arc_stroke_contact(
                first.start2,
                first.end2,
                first.arc,
                first.radius2,
                second.start2,
                second.end2,
                second.arc,
                second.radius2,
            )
        except GerberInputError:
            return None
    return segments_within(
        first.start2,
        first.end2,
        second.start2,
        second.end2,
        first.radius2 + second.radius2,
    )


def point_within_primitive(point2: Point2, primitive: CopperPrimitive, radius2: int) -> bool:
    return point_segment_within(point2, primitive.start2, primitive.end2, radius2)


def point_within_pad_flash(point2: Point2, shape: CopperShape, tolerance2: int) -> bool:
    if isinstance(shape, CopperPrimitive):
        return shape.is_pad_flash and point_within_primitive(
            point2, shape, shape.radius2 + tolerance2
        )
    return point_within_pad_flash_region(point2, shape, tolerance2)


def validate_plated_terminals(records: tuple[IPCD356Record, ...]) -> tuple[IPCD356Record, ...]:
    """Return conductive test records, rejecting unsupported net or coordinate fields."""
    terminals: list[IPCD356Record] = []
    for record in records:
        if record.code in {"027", "367"}:
            continue
        if record.net is None:
            raise ValueError(f"IPC-D-356 {record.code} record has no net name")
        if record.point_nm is None:
            raise ValueError(f"IPC-D-356 {record.code} record has no supported coordinates")
        if record.code in {"307", "317"} and (
            record.plating != "P" or record.drill_diameter_nm is None
        ):
            raise ValueError(
                f"IPC-D-356 {record.code} via record has no supported plated drill field"
            )
        if record.code == "307" and record.layer_span is None:
            raise ValueError("IPC-D-356 307 via record has no supported layer span")
        if record.code == "327" and record.drill_diameter_nm is not None and record.plating != "P":
            raise ValueError("IPC-D-356 327 component pin has an unsupported plating field")
        terminals.append(record)
    if not terminals:
        raise ValueError("IPC-D-356 contains no supported conductive terminals")
    return tuple(terminals)
