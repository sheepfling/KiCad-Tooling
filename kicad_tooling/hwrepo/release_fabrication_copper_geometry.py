"""Parse a bounded positive-polarity KiCad X2 Gerber geometry subset."""

from __future__ import annotations

import re
from dataclasses import dataclass
from decimal import Decimal, InvalidOperation
from pathlib import Path

from .release_ipcd356 import IPCD356Record

_FILE_FUNCTION = re.compile(r"^%TF\.FileFunction,([^*]+)\*%$")
_COORDINATE = re.compile(r"^X([+-]?\d+)Y([+-]?\d+)D0?([123])\*?$")
_CIRCLE_APERTURE = re.compile(r"^%ADD(?P<code>\d+)C,(?P<diameter>\d+(?:\.\d+)?)\*%$")
_APERTURE_SELECT = re.compile(r"^D(?P<code>\d+)\*?$")
_NET_ATTRIBUTE = re.compile(r"^%TO\.N,(?P<net>[^*]+)\*%$")
_APERTURE_ATTRIBUTE = re.compile(r"^%TA\.AperFunction,(?P<function>[^,*]+)(?:,[^*]*)?\*%$")
_PAD_FUNCTIONS = frozenset({"SMDPad", "ComponentPad", "ViaPad"})

Point2 = tuple[int, int]


class GerberInputError(ValueError):
    """The Gerber uses content outside the review's declared geometry subset."""


@dataclass(frozen=True)
class CopperPrimitive:
    """A circular flash or circularly stroked line in doubled nanometers."""

    layer: str
    layer_index: int
    net: str
    aperture_function: str
    start2: Point2
    end2: Point2
    radius2: int
    is_flash: bool

    @property
    def is_pad_flash(self) -> bool:
        return self.is_flash and self.aperture_function in _PAD_FUNCTIONS


@dataclass(frozen=True)
class CopperGerber:
    layer: str
    layer_index: int
    primitives: tuple[CopperPrimitive, ...]


@dataclass(frozen=True)
class GerberIdentity:
    is_copper: bool
    layer: str | None = None
    layer_index: int | None = None


def gerber_identity(path: Path) -> GerberIdentity:
    """Read the X2 file function; non-copper artwork is outside this analysis."""
    lines = _read_ascii(path)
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


def parse_copper_gerber(path: Path) -> CopperGerber:
    """Parse positive, absolute metric X2 circle flashes and linear strokes."""
    lines = _read_ascii(path)
    identity = gerber_identity(path)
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
    ended = False

    for line_number, line in enumerate(lines, start=1):
        if line.startswith(("G04", "%TF.", "%FS", "%MO")) or line in {"", "G01*", "G1*", "%LPD*%"}:
            continue
        if line == "M02*":
            ended = True
            continue
        if line in {"%LPC*%", "%LPD*%"} and line != "%LPD*%":
            raise GerberInputError(f"{path.name}:{line_number} uses clear image polarity")
        if line.startswith("%LP"):
            if line != "%LPD*%":
                raise GerberInputError(f"{path.name}:{line_number} uses unsupported image polarity")
            continue
        function_match = _APERTURE_ATTRIBUTE.fullmatch(line)
        if function_match is not None:
            pending_function = function_match.group("function")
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
            active_net = net_match.group("net")
            continue
        if line == "%TD*%":
            active_net = None
            pending_function = None
            continue

        coordinate_match = _COORDINATE.fullmatch(line)
        if coordinate_match is not None:
            x2, y2 = int(coordinate_match.group(1)) * 2, int(coordinate_match.group(2)) * 2
            operation = int(coordinate_match.group(3))
            point = (x2, y2)
            if operation == 2:
                current = point
                continue
            if active_aperture is None or active_aperture not in apertures:
                raise GerberInputError(
                    f"{path.name}:{line_number} draws without a supported aperture"
                )
            if active_net is None:
                raise GerberInputError(f"{path.name}:{line_number} has no X2 net attribution")
            diameter_nm, aperture_function = apertures[active_aperture]
            if operation == 1:
                if current is None or aperture_function != "Conductor":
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
                if aperture_function not in _PAD_FUNCTIONS | {"Conductor"}:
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
    return CopperGerber(identity.layer, identity.layer_index, tuple(primitives))


def _read_ascii(path: Path) -> tuple[str, ...]:
    try:
        return tuple(path.read_text(encoding="ascii").splitlines())
    except UnicodeError as exc:
        raise GerberInputError(f"{path.name} is not ASCII Gerber text") from exc


def _millimeters_to_nm(value: str, path: Path, line_number: int) -> int:
    try:
        nm = Decimal(value) * 1_000_000
    except InvalidOperation as exc:
        raise GerberInputError(f"{path.name}:{line_number} has an invalid aperture size") from exc
    if nm != nm.to_integral_value():
        raise GerberInputError(f"{path.name}:{line_number} aperture is finer than 1 nm")
    return int(nm)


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
