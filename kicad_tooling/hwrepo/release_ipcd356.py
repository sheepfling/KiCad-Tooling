"""Read the supported fixed-width records from KiCad 10 IPC-D-356 exports."""

from __future__ import annotations

import re
from dataclasses import dataclass
from pathlib import Path
from typing import Literal, cast

_COORDINATE = re.compile(r"X([+-]\d{6})Y([+-]\d{6})")
_HOLE = re.compile(r"D(?P<diameter>\d{4})(?P<plating>[PU])")
_LAYER_SPAN = re.compile(r"L(?P<start>\d{2})L(?P<end>\d{2})")

Point = tuple[int, int]
RecordCode = Literal["027", "307", "317", "327", "367"]
PlatingCode = Literal["P", "U"]
LayerSpan = tuple[int, int]


@dataclass(frozen=True)
class IPCD356Record:
    """A normalized supported test record; absent fields remain explicit."""

    code: RecordCode
    net: str | None
    point_nm: Point | None
    drill_diameter_nm: int | None
    plating: PlatingCode | None
    layer_span: LayerSpan | None = None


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
    normalized_headers = {tuple(line.split()) for line in lines if line.startswith("P")}
    if any(
        header[:2] == ("P", key) and header != expected
        for header in normalized_headers
        for key, expected in (
            ("CODE", ("P", "CODE", "00")),
            ("UNITS", ("P", "UNITS", "CUST", "0")),
        )
    ):
        raise ValueError("IPC-D-356 header contains conflicting code or units")
    if ("P", "CODE", "00") not in normalized_headers or (
        "P",
        "UNITS",
        "CUST",
        "0",
    ) not in normalized_headers:
        raise ValueError("IPC-D-356 header is outside the supported KiCad 10 format")
    versions = {header for header in normalized_headers if header[:2] == ("P", "VER")}
    if len(versions) > 1:
        raise ValueError("IPC-D-356 header contains conflicting versions")
    d356a = ("P", "VER", "IPC-D-356A") in versions

    records: list[IPCD356Record] = []
    terminal = False
    records_started = False
    for line_number, line in enumerate(lines, start=1):
        if line.strip() == "999":
            if terminal:
                raise ValueError("IPC-D-356 evidence repeats the 999 terminator")
            terminal = True
            continue
        if terminal:
            if line.strip():
                raise ValueError("IPC-D-356 evidence contains data after the 999 terminator")
            continue
        if line.startswith("P"):
            if records_started:
                raise ValueError("IPC-D-356 header appears after records")
            continue
        if not line.strip():
            continue
        records_started = True
        code = line[:3]
        if code not in {"027", "307", "317", "327", "367"}:
            raise ValueError(f"IPC-D-356 record {code!r} at line {line_number} is unsupported")

        if code in {"027", "307"} and not d356a:
            raise ValueError(f"IPC-D-356 {code} record at line {line_number} requires D356A")
        if code in {"027", "307"} and len(line) != 80:
            raise ValueError(f"IPC-D-356 {code} record at line {line_number} is not 80 columns")

        span: LayerSpan | None = None
        if code == "307":
            span_field = line[74:80]
            layer_span = _LAYER_SPAN.fullmatch(span_field)
            if layer_span is None:
                raise ValueError(f"IPC-D-356 307 layer span at line {line_number} is unsupported")
            span = (int(layer_span.group("start")), int(layer_span.group("end")))
            if span[0] < 1 or span[0] >= span[1]:
                raise ValueError(f"IPC-D-356 307 layer span at line {line_number} is invalid")
        elif code == "027" and line[74:80].strip():
            raise ValueError(f"IPC-D-356 027 record at line {line_number} has unexpected span data")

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
                layer_span=span,
            )
        )
    if not terminal:
        raise ValueError("IPC-D-356 evidence has no 999 terminator")
    _validate_via_continuations(tuple(records))
    return tuple(records)


def validate_ipcd356_via_layer_spans(
    records: tuple[IPCD356Record, ...], expected_copper_layer_count: int
) -> None:
    """Check that D356A blind and buried spans fit the selected copper stack."""
    via_indexes = tuple(index for index, record in enumerate(records) if record.code == "307")
    for index in via_indexes:
        span = records[index].layer_span
        assert span is not None
        start, end = span
        if end > expected_copper_layer_count:
            raise ValueError("IPC-D-356 307 layer span exceeds the selected copper stack")
        if start == 1 and end == expected_copper_layer_count:
            raise ValueError("IPC-D-356 307 layer span covers the full stack; expected 317")

    for index in via_indexes:
        record = records[index]
        assert record.layer_span is not None
        start, end = record.layer_span
        touches_outer_layer = start == 1 or end == expected_copper_layer_count
        next_record = records[index + 1] if index + 1 < len(records) else None
        has_continuation = next_record is not None and next_record.code == "027"
        if touches_outer_layer != has_continuation:
            raise ValueError("IPC-D-356 blind-via 027 continuation does not match its layer span")


def _validate_via_continuations(records: tuple[IPCD356Record, ...]) -> None:
    """Require each 027 continuation to immediately describe its preceding 307 via."""
    for index, record in enumerate(records):
        if record.code != "027":
            continue
        previous = records[index - 1] if index else None
        if (
            previous is None
            or previous.code != "307"
            or previous.net != record.net
            or previous.point_nm != record.point_nm
        ):
            raise ValueError("IPC-D-356 027 record is not attached to its matching 307 via")


def validate_plated_terminals(records: tuple[IPCD356Record, ...]) -> tuple[IPCD356Record, ...]:
    """Return conductive D356 records, rejecting unsupported net or coordinate fields."""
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
