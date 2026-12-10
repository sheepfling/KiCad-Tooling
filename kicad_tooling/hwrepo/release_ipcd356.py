"""Read the supported fixed-width records from KiCad 10 IPC-D-356 exports."""

from __future__ import annotations

import re
from dataclasses import dataclass
from pathlib import Path
from typing import Literal, cast

_COORDINATE = re.compile(r"X([+-]\d{6})Y([+-]\d{6})")
_HOLE = re.compile(r"D(?P<diameter>\d{4})(?P<plating>[PU])")

Point = tuple[int, int]
RecordCode = Literal["317", "327", "367"]
PlatingCode = Literal["P", "U"]


@dataclass(frozen=True)
class IPCD356Record:
    """A normalized supported test record; absent fields remain explicit."""

    code: RecordCode
    net: str | None
    point_nm: Point | None
    drill_diameter_nm: int | None
    plating: PlatingCode | None


def parse_ipcd356(path: Path, *, content: bytes | None = None) -> tuple[IPCD356Record, ...]:
    """Parse KiCad 10's fixed-width 0.0001-inch coordinate records."""
    try:
        content = path.read_bytes() if content is None else content
    except UnicodeError as exc:
        raise ValueError("IPC-D-356 evidence is not ASCII text") from exc
    return parse_ipcd356_bytes(content)


def parse_ipcd356_bytes(content: bytes) -> tuple[IPCD356Record, ...]:
    """Parse captured KiCad 10 bytes without reopening their source path."""
    try:
        lines = content.decode("ascii").splitlines()
    except UnicodeError as exc:
        raise ValueError("IPC-D-356 evidence is not ASCII text") from exc
    if "P  CODE 00" not in lines or "P  UNITS CUST 0" not in lines:
        raise ValueError("IPC-D-356 header is outside the supported KiCad 10 format")

    records: list[IPCD356Record] = []
    terminal = False
    for line_number, line in enumerate(lines, start=1):
        if line.startswith("999"):
            terminal = True
            break
        if line.startswith("P") or not line.strip():
            continue
        code = line[:3]
        if code not in {"317", "327", "367"}:
            raise ValueError(f"IPC-D-356 record {code!r} at line {line_number} is unsupported")

        hole_field = line[32:38].strip()
        diameter_nm: int | None = None
        plating: Literal["P", "U"] | None = None
        if hole_field:
            hole = _HOLE.fullmatch(hole_field)
            if hole is None:
                raise ValueError(f"IPC-D-356 drill field at line {line_number} is unsupported")
            diameter_nm = int(hole.group("diameter")) * 2_540
            plating = cast(PlatingCode, hole.group("plating"))
            if diameter_nm <= 0:
                raise ValueError(f"IPC-D-356 drill at line {line_number} has a zero diameter")

        coordinate = _COORDINATE.search(line)
        point = (
            (int(coordinate.group(1)) * 2_540, int(coordinate.group(2)) * 2_540)
            if coordinate is not None
            else None
        )
        if diameter_nm is not None and point is None:
            raise ValueError(
                f"IPC-D-356 drill record at line {line_number} has no supported coordinates"
            )
        records.append(
            IPCD356Record(
                code=cast(RecordCode, code),
                net=line[3:19].strip() or None,
                point_nm=point,
                drill_diameter_nm=diameter_nm,
                plating=plating,
            )
        )
    if not terminal:
        raise ValueError("IPC-D-356 evidence has no 999 terminator")
    return tuple(records)
