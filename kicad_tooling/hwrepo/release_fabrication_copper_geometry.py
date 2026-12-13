"""Parse a bounded positive-polarity KiCad X2 Gerber geometry subset."""

from __future__ import annotations

import re
from dataclasses import dataclass
from decimal import Decimal, InvalidOperation
from pathlib import Path
from typing import Literal, cast

from .release_fabrication_copper_arcs import (
    GerberArc,
    arc_bounds,
    arc_polyline,
    arc_stroke_contact,
    arc_stroke_region_contact,
)
from .release_fabrication_copper_region_arcs import append_region_arc
from .release_fabrication_copper_regions import (
    CopperRegion,
    GerberInputError,
    Point2,
    point_segment_within,
    primitive_touches_region,
    regions_touch,
    segments_within,
    validate_region_contours,
    validate_region_vertices,
)
from .release_ipcd356 import IPCD356Record

_FILE_FUNCTION = re.compile(r"^%TF\.FileFunction,([^*]+)\*%$")
_COORDINATE = re.compile(r"^X([+-]?\d+)Y([+-]?\d+)D0?([123])\*?$")
_ARC_COORDINATE = re.compile(
    r"^X(?P<x>[+-]?\d+)Y(?P<y>[+-]?\d+)I(?P<i>[+-]?\d+)J(?P<j>[+-]?\d+)D0?1\*?$"
)
_CIRCLE_APERTURE = re.compile(r"^%ADD(?P<code>\d+)C,(?P<diameter>\d+(?:\.\d+)?)\*%$")
_APERTURE_SELECT = re.compile(r"^D(?P<code>\d+)\*?$")
_NET_ATTRIBUTE = re.compile(r"^%TO\.N,(?P<net>[^*]+)\*%$")
_APERTURE_ATTRIBUTE = re.compile(r"^%TA\.AperFunction,(?P<function>[^,*]+)(?:,[^*]*)?\*%$")
_PAD_FUNCTIONS = frozenset({"SMDPad", "ComponentPad", "ViaPad"})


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
        return self.is_flash and self.aperture_function in _PAD_FUNCTIONS


CopperShape = CopperPrimitive | CopperRegion


@dataclass(frozen=True)
class CopperGerber:
    layer: str
    layer_index: int
    primitives: tuple[CopperPrimitive, ...]
    regions: tuple[CopperRegion, ...] = ()


@dataclass(frozen=True)
class GerberIdentity:
    is_copper: bool
    layer: str | None = None
    layer_index: int | None = None


def gerber_identity(path: Path, *, content: bytes | None = None) -> GerberIdentity:
    """Read the X2 file function; non-copper artwork is outside this analysis."""
    lines = _decode_ascii(path.read_bytes() if content is None else content, path.name)
    declarations = tuple(match for line in lines if (match := _FILE_FUNCTION.fullmatch(line)))
    if len(declarations) != 1:
        raise GerberInputError(f"{path.name} needs exactly one X2 file-function declaration")
    fields = tuple(field.strip() for field in declarations[0].group(1).split(","))
    if fields[0] != "Copper":
        return GerberIdentity(is_copper=False)
    if len(fields) != 3 or not re.fullmatch(r"L[1-9]\d*", fields[1]):
        raise GerberInputError(f"{path.name} has an unsupported copper file function")
    index = int(fields[1][1:])
    suffix = fields[2]
    if suffix == "Top" and index == 1:
        layer = "F.Cu"
    elif suffix == "Bot":
        layer = "B.Cu"
    elif suffix in {"Inr", "Inner"}:
        layer = f"In{index - 1}.Cu"
    else:
        raise GerberInputError(f"{path.name} has an unsupported copper layer position")
    return GerberIdentity(is_copper=True, layer=layer, layer_index=index)


def parse_copper_gerber(path: Path, *, content: bytes | None = None) -> CopperGerber:
    """Parse positive X2 circular primitives and bounded copper regions."""
    content = path.read_bytes() if content is None else content
    lines = _decode_ascii(content, path.name)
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

    apertures: dict[int, tuple[int, str]] = {}
    pending_function: str | None = None
    active_aperture: int | None = None
    active_net: str | None = None
    current: Point2 | None = None
    primitives: list[CopperPrimitive] = []
    regions: list[CopperRegion] = []
    region_vertices: list[Point2] | None = None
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
            if active_net is None or pending_function != "Conductor":
                raise GerberInputError(
                    f"{path.name}:{line_number} region lacks Conductor function or net attribution"
                )
            region_vertices = []
            region_net = str(active_net)
            region_boundary_error2 = 0
            current = None
            continue
        if line == "G37*":
            if region_vertices is None or region_net is None:
                raise GerberInputError(f"{path.name}:{line_number} closes no copper region")
            if region_boundary_error2:
                vertices = validate_region_vertices(region_vertices, path, line_number)
                holes: tuple[tuple[Point2, ...], ...] = ()
            else:
                vertices, holes = validate_region_contours(region_vertices, path, line_number)
            regions.append(
                CopperRegion(
                    identity.layer,
                    identity.layer_index,
                    region_net,
                    vertices,
                    holes,
                    region_boundary_error2,
                )
            )
            region_vertices = None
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
            pending_function = str(function_match.group("function"))
            continue
        aperture_match = _CIRCLE_APERTURE.fullmatch(line)
        if aperture_match is not None:
            if pending_function is None:
                raise GerberInputError(
                    f"{path.name}:{line_number} defines an aperture without an X2 function"
                )
            diameter_nm = _millimeters_to_nm(aperture_match.group("diameter"), path, line_number)
            if diameter_nm <= 0:
                raise GerberInputError(f"{path.name}:{line_number} has a zero-sized aperture")
            code = int(aperture_match.group("code"))
            if code in apertures:
                raise GerberInputError(f"{path.name}:{line_number} repeats aperture D{code}")
            apertures[code] = (diameter_nm, pending_function)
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
                )
                region_boundary_error2 = max(region_boundary_error2, arc_error2)
                current = point
                continue
            if active_aperture is None or active_aperture not in apertures:
                raise GerberInputError(
                    f"{path.name}:{line_number} draws without a supported aperture"
                )
            if active_net is None:
                raise GerberInputError(f"{path.name}:{line_number} has no X2 net attribution")
            aperture = cast(tuple[int, str], apertures[cast(int, active_aperture)])
            diameter_nm = int(aperture[0])
            aperture_function = str(aperture[1])
            if aperture_function != "Conductor" or current is None:
                raise GerberInputError(
                    f"{path.name}:{line_number} is not a supported circular conductor stroke"
                )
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
                    str(active_net),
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
            if active_aperture is None or active_aperture not in apertures:
                raise GerberInputError(
                    f"{path.name}:{line_number} draws without a supported aperture"
                )
            if active_net is None:
                raise GerberInputError(f"{path.name}:{line_number} has no X2 net attribution")
            aperture = cast(tuple[int, str], apertures[cast(int, active_aperture)])
            diameter_nm = int(aperture[0])
            aperture_function = str(aperture[1])
            if operation == 1:
                if current is None or aperture_function != "Conductor":
                    raise GerberInputError(
                        f"{path.name}:{line_number} is not a supported conductor stroke"
                    )
                primitives.append(
                    CopperPrimitive(
                        identity.layer,
                        identity.layer_index,
                        str(active_net),
                        aperture_function,
                        current,
                        point,
                        diameter_nm,
                        False,
                    )
                )
            else:
                if aperture_function not in _PAD_FUNCTIONS | {"Conductor"}:
                    raise GerberInputError(
                        f"{path.name}:{line_number} uses unsupported flash function "
                        f"{aperture_function!r}"
                    )
                primitives.append(
                    CopperPrimitive(
                        identity.layer,
                        identity.layer_index,
                        str(active_net),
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


def _decode_ascii(content: bytes, source_name: str) -> tuple[str, ...]:
    try:
        return tuple(content.decode("ascii").splitlines())
    except UnicodeError as exc:
        raise GerberInputError(f"{source_name} is not ASCII Gerber text") from exc


def _millimeters_to_nm(value: str, path: Path, line_number: int) -> int:
    try:
        nm = Decimal(value) * 1_000_000
    except InvalidOperation as exc:
        raise GerberInputError(f"{path.name}:{line_number} has an invalid aperture size") from exc
    if nm != nm.to_integral_value():
        raise GerberInputError(f"{path.name}:{line_number} aperture is finer than 1 nm")
    return int(nm)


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


def validate_plated_terminals(records: tuple[IPCD356Record, ...]) -> tuple[IPCD356Record, ...]:
    """Return conductive test records, rejecting unsupported net or coordinate fields."""
    terminals: list[IPCD356Record] = []
    for record in records:
        if record.code == "367":
            continue
        if record.net is None:
            raise ValueError(f"IPC-D-356 {record.code} record has no net name")
        if record.point_nm is None:
            raise ValueError(f"IPC-D-356 {record.code} record has no supported coordinates")
        if record.code == "317" and (record.plating != "P" or record.drill_diameter_nm is None):
            raise ValueError("IPC-D-356 317 via record has no supported plated drill field")
        if record.code == "327" and record.drill_diameter_nm is not None and record.plating != "P":
            raise ValueError("IPC-D-356 327 component pin has an unsupported plating field")
        terminals.append(record)
    if not terminals:
        raise ValueError("IPC-D-356 contains no supported conductive terminals")
    return tuple(terminals)
