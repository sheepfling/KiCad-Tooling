"""Bounded X2 identity recovery for Gerber copper regions."""

from __future__ import annotations

import re
from dataclasses import dataclass

from .pcb_gerber_x2_errors import IncompleteGerberEvidence

_GERBER_TOKEN = re.compile(r"%[^%]*%|[^*%]*\*", re.DOTALL)
_ATTRIBUTE = re.compile(r"^(TO|TD)(?:\.([^,]+))?(?:,(.*))?$")
_COORDINATE_FORMAT = re.compile(r"^FS([LT])([AI])X(\d)(\d)Y(\d)(\d)$")
_COORDINATE_WORD = re.compile(r"([XY])([+-]?\d+)")
_D_CODE = re.compile(r"D(\d+)$")
_REGION_BOUNDARY = re.compile(r"G36|G37")


@dataclass(frozen=True, slots=True)
class _GerberCoordinateFormat:
    zero_suppression: str
    x_width: int
    y_width: int


def _gerber_coordinate_format(source_text: str) -> _GerberCoordinateFormat:
    """Read the fixed Gerber coordinate format supported by X2 geometry."""
    selected: _GerberCoordinateFormat | None = None
    for match in _GERBER_TOKEN.finditer(source_text):
        token = match.group()
        if not token.startswith("%"):
            continue
        command = token[1:-1].strip().rstrip("*").strip()
        if not command.startswith("FS"):
            continue
        record = _COORDINATE_FORMAT.fullmatch(command)
        if record is None:
            raise IncompleteGerberEvidence("Gerber X2 copper uses an unsupported coordinate format")
        suppression, mode, x_integer, x_fraction, y_integer, y_fraction = record.groups()
        if mode != "A":
            raise IncompleteGerberEvidence(
                "Incremental Gerber coordinates are unsupported for X2 geometry"
            )
        current = _GerberCoordinateFormat(
            suppression,
            int(x_integer) + int(x_fraction),
            int(y_integer) + int(y_fraction),
        )
        if selected is not None and current != selected:
            raise IncompleteGerberEvidence(
                "Gerber coordinate format changes are unsupported for X2 geometry"
            )
        selected = current
    if selected is None:
        raise IncompleteGerberEvidence("Gerber X2 copper has no coordinate format")
    return selected


def _coordinate_integer(value: str, width: int, suppression: str) -> int:
    sign = -1 if value.startswith("-") else 1
    digits = value.lstrip("+-")
    if len(digits) > width:
        raise IncompleteGerberEvidence("Gerber coordinate exceeds its declared format")
    digits = digits.zfill(width) if suppression == "L" else digits.ljust(width, "0")
    return sign * int(digits)


def _updated_position(
    command: str,
    current: tuple[int, int],
    coordinate_format: _GerberCoordinateFormat,
) -> tuple[tuple[int, int], bool]:
    words = tuple(_COORDINATE_WORD.finditer(command))
    axes = tuple(match.group(1) for match in words)
    if len(set(axes)) != len(axes) or any(axis not in {"X", "Y"} for axis in axes):
        raise IncompleteGerberEvidence("Gerber coordinate words are malformed")
    remainder = _COORDINATE_WORD.sub("", command)
    if "X" in remainder or "Y" in remainder or "x" in command or "y" in command:
        raise IncompleteGerberEvidence("Gerber coordinate words are malformed")
    if not words:
        return current, False

    values = {match.group(1): match.group(2) for match in words}
    widths = {"X": coordinate_format.x_width, "Y": coordinate_format.y_width}
    result = list(current)
    for index, axis in enumerate(("X", "Y")):
        value = values.get(axis)
        if value is None:
            continue
        decoded = _coordinate_integer(value, widths[axis], coordinate_format.zero_suppression)
        result[index] = decoded
    return (result[0], result[1]), True


def region_object_attributes(
    source_text: str, expected_regions: int
) -> tuple[dict[str, tuple[str, ...]], ...]:
    """Recover region X2 object attributes omitted by Gerbonara 1.5.0.

    Gerbonara 1.5.0 emits one Region object per contour. The current object
    attributes therefore repeat for each contour in a G36/G37 statement, and
    the returned records align with parser objects after their count is checked.
    """
    coordinate_format = _gerber_coordinate_format(source_text)
    attributes: dict[str, tuple[str, ...]] = {}
    regions: list[dict[str, tuple[str, ...]]] = []
    in_region = False
    contour_has_segment = False
    contour_start: tuple[int, int] | None = None
    current_position = (0, 0)
    active_draw_code: int | None = None

    for match in _GERBER_TOKEN.finditer(source_text):
        token = match.group()
        if token.startswith("%"):
            content = token[1:-1].strip().rstrip("*").strip()
            if content.startswith("FS"):
                continue
            attribute = _ATTRIBUTE.fullmatch(content)
            if attribute is None:
                continue
            kind, raw_name, raw_values = attribute.groups()
            if kind == "TO":
                if in_region:
                    raise IncompleteGerberEvidence(
                        "Gerber X2 attributes change inside a copper region"
                    )
                if not raw_name or raw_values is None:
                    raise IncompleteGerberEvidence("Gerber X2 object attribute is incomplete")
                values = tuple(raw_values.split(","))
                if not all(values):
                    raise IncompleteGerberEvidence("Gerber X2 object attribute has an empty value")
                attributes[f".{raw_name}"] = values
            elif raw_name is None:
                if raw_values is not None:
                    raise IncompleteGerberEvidence("Gerber X2 attribute reset is malformed")
                if in_region:
                    raise IncompleteGerberEvidence(
                        "Gerber X2 attributes change inside a copper region"
                    )
                attributes.clear()
            else:
                if raw_values is not None:
                    raise IncompleteGerberEvidence("Gerber X2 attribute deletion is malformed")
                if in_region:
                    raise IncompleteGerberEvidence(
                        "Gerber X2 attributes change inside a copper region"
                    )
                name = f".{raw_name}"
                attributes.pop(name, None)
            continue

        command = token[:-1].strip()
        if not command or command.startswith("G04"):
            continue
        boundaries = tuple(_REGION_BOUNDARY.finditer(command))
        if boundaries:
            if (
                len(boundaries) != 1
                or command != boundaries[0].group()
                or _COORDINATE_WORD.search(command)
                or _D_CODE.search(command)
            ):
                raise IncompleteGerberEvidence("Gerber region boundary command is malformed")
            boundary = boundaries[0].group()
            if boundary == "G36":
                if in_region:
                    raise IncompleteGerberEvidence("Gerber copper regions are nested")
                in_region = True
                contour_has_segment = False
                contour_start = None
            else:
                if not in_region:
                    raise IncompleteGerberEvidence("Gerber copper region ends without a start")
                if contour_start is None or not contour_has_segment:
                    raise IncompleteGerberEvidence(
                        "Gerber copper region has an empty or incomplete contour"
                    )
                if current_position != contour_start:
                    raise IncompleteGerberEvidence(
                        "Gerber copper region contour does not explicitly close"
                    )
                regions.append(dict(attributes))
                in_region = False
                contour_start = None
                contour_has_segment = False
            continue

        next_position, has_coordinates = _updated_position(
            command, current_position, coordinate_format
        )
        draw_match = _D_CODE.search(command)
        draw_code = active_draw_code
        if draw_match is not None:
            parsed_code = int(draw_match.group(1))
            if parsed_code in (1, 2, 3):
                draw_code = active_draw_code = parsed_code
            elif in_region or has_coordinates:
                raise IncompleteGerberEvidence("Unsupported Gerber D-code inside a copper region")
        if not has_coordinates and draw_match is None:
            continue
        if has_coordinates and draw_code is None:
            raise IncompleteGerberEvidence("Gerber coordinates have no active D-code")
        if in_region and draw_code == 3:
            raise IncompleteGerberEvidence("Gerber flashes inside copper regions are unsupported")
        if in_region and draw_code == 2:
            if contour_start is not None:
                if not contour_has_segment:
                    raise IncompleteGerberEvidence("Gerber copper region has an empty contour")
                if current_position != contour_start:
                    raise IncompleteGerberEvidence(
                        "Gerber copper region contour does not explicitly close"
                    )
                regions.append(dict(attributes))
            current_position = next_position
            contour_start = current_position
            contour_has_segment = False
        else:
            current_position = next_position
            if in_region and draw_code == 1:
                if contour_start is None:
                    raise IncompleteGerberEvidence(
                        "Gerber copper region draws before its first contour move"
                    )
                contour_has_segment = True

    if in_region:
        raise IncompleteGerberEvidence("Gerber copper region is not closed")
    if len(regions) != expected_regions:
        raise IncompleteGerberEvidence(
            "Gerber region identity count does not match parsed copper regions"
        )
    return tuple(regions)
