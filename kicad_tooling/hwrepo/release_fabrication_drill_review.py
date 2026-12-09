"""Compare native KiCad IPC-D-356 plated locations with exported plated drills."""

from __future__ import annotations

import re
from collections.abc import Iterable
from decimal import Decimal, InvalidOperation
from pathlib import Path
from typing import Literal

from .release_fabrication_models import FabricationDrillFinding, FabricationDrillReview

SUPPORTED_KICAD_VERSIONS = frozenset({"10.0.0", "10.0.5"})
_D356_COORDINATE = re.compile(r"X([+-]\d{6})Y([+-]\d{6})")
_EXCELLON_HIT = re.compile(
    r"^X(?P<x>[+-]?(?:\d+(?:\.\d*)?|\.\d+))Y(?P<y>[+-]?(?:\d+(?:\.\d*)?|\.\d+))$"
)
_TOLERANCE_NM = 5_000


def review_plated_drill_locations(
    d356_path: Path,
    drill_paths: Iterable[Path],
    *,
    kicad_version: str,
    coordinate_origin: Literal["absolute", "plot"],
    assembly_variant: str | None = None,
) -> FabricationDrillReview:
    """Return a non-blocking review of the supported IPC and Excellon subset."""
    if kicad_version not in SUPPORTED_KICAD_VERSIONS:
        return _unsupported(
            kicad_version,
            coordinate_origin,
            f"KiCad {kicad_version} has no validated fabrication parser profile.",
        )
    if coordinate_origin != "absolute":
        return _unsupported(
            kicad_version,
            coordinate_origin,
            "Plot-origin drill coordinates are not compared with the absolute IPC-D-356 origin.",
        )
    if assembly_variant is not None:
        return _unsupported(
            kicad_version,
            coordinate_origin,
            "KiCad 10 IPC-D-356 export has no assembly-variant option, so outputs are not comparable.",
        )
    try:
        netlist_hits = _parse_d356_plated_locations(d356_path)
        plated_files = tuple(path for path in drill_paths if _is_plated_drill_file(path))
        if not plated_files:
            return _unsupported(
                kicad_version,
                coordinate_origin,
                "No plated Excellon file with a KiCad plated PTH file-function header was found.",
                netlist_count=len(netlist_hits),
            )
        drill_hits: set[tuple[int, int]] = set()
        for path in plated_files:
            drill_hits.update(_parse_excellon_hits(path))
    except OSError as exc:
        return _unsupported(
            kicad_version,
            coordinate_origin,
            f"Fabrication evidence could not be read ({type(exc).__name__}).",
        )
    except (UnicodeError, InvalidOperation, ValueError) as exc:
        return _unsupported(kicad_version, coordinate_origin, str(exc))

    matched_drills: dict[tuple[int, int], tuple[int, int]] = {}
    missing_points: list[tuple[int, int]] = []
    for point in sorted(netlist_hits):
        if not _assign_nearby_drill(point, drill_hits, matched_drills, set()):
            missing_points.append(point)
    missing = tuple(missing_points)
    unexpected = tuple(sorted(drill_hits - set(matched_drills)))
    if not netlist_hits and not drill_hits:
        return _unsupported(
            kicad_version,
            coordinate_origin,
            "No plated drill locations were available for a positive comparison.",
        )
    findings = tuple(
        [
            FabricationDrillFinding(
                code="MISSING_PLATED_DRILL",
                location=_format_location(point),
                message="IPC-D-356 lists a plated through location without a nearby plated drill hit.",
            )
            for point in missing
        ]
        + [
            FabricationDrillFinding(
                code="UNEXPECTED_PLATED_DRILL",
                location=_format_location(point),
                message="The plated drill output has a hit with no nearby IPC-D-356 plated location.",
            )
            for point in unexpected
        ]
    )
    return FabricationDrillReview(
        status="REVIEW" if findings else "MATCHED",
        kicad_version=kicad_version,
        coordinate_origin=coordinate_origin,
        tolerance_nm=_TOLERANCE_NM,
        netlist_plated_location_count=len(netlist_hits),
        plated_drill_hit_count=len(drill_hits),
        matched_location_count=len(matched_drills),
        findings=findings,
    )


def _parse_d356_plated_locations(path: Path) -> set[tuple[int, int]]:
    try:
        lines = path.read_text(encoding="ascii").splitlines()
    except UnicodeError as exc:
        raise ValueError("IPC-D-356 evidence is not ASCII text") from exc
    if "P  CODE 00" not in lines or "P  UNITS CUST 0" not in lines:
        raise ValueError("IPC-D-356 header is outside the supported KiCad 10 format")
    points: set[tuple[int, int]] = set()
    terminal = False
    for line_number, line in enumerate(lines, start=1):
        if line.startswith("999"):
            terminal = True
            break
        if line.startswith("P") or not line.strip():
            continue
        record = line[:3]
        if record == "317":
            match = _D356_COORDINATE.search(line)
            if match is None:
                raise ValueError(
                    f"IPC-D-356 plated record at line {line_number} has no supported coordinates"
                )
            # KiCad 10 emits these coordinates in 0.0001 inch units.
            points.add((int(match.group(1)) * 2_540, int(match.group(2)) * 2_540))
        elif record != "327":
            raise ValueError(f"IPC-D-356 record {record!r} at line {line_number} is unsupported")
    if not terminal:
        raise ValueError("IPC-D-356 evidence has no 999 terminator")
    return points


def _is_plated_drill_file(path: Path) -> bool:
    try:
        lines = path.read_text(encoding="ascii").splitlines()
    except UnicodeError as exc:
        raise ValueError(f"Drill file {path.name} is not ASCII text") from exc
    file_functions = tuple(line for line in lines if "TF.FileFunction" in line)
    if not file_functions:
        return False
    return any(",Plated," in line and line.rstrip().endswith(",PTH") for line in file_functions)


def _parse_excellon_hits(path: Path) -> set[tuple[int, int]]:
    lines = path.read_text(encoding="ascii").splitlines()
    format_header = next((line for line in lines if "FORMAT=" in line), "")
    if (
        not lines
        or lines[0] != "M48"
        or "METRIC" not in lines
        or "G90" not in lines
        or "%" not in lines
        or "M30" not in lines
        or not all(token in format_header for token in ("absolute", "metric", "decimal"))
        or any(line in {"G91", "INCH", "ICI,ON"} for line in lines)
    ):
        raise ValueError(f"Drill file {path.name} is outside the supported absolute metric format")
    hits: set[tuple[int, int]] = set()
    defined_tools: set[str] = set()
    active_tool: str | None = None
    in_tool_table = True
    for line_number, raw_line in enumerate(lines, start=1):
        line = raw_line.strip()
        if not line or line.startswith(";") or line in {"M48", "%", "G90", "G05", "M30", "METRIC"}:
            if line == "%":
                in_tool_table = False
            continue
        if in_tool_table and line.startswith("T"):
            tool_match = re.fullmatch(r"T(?P<tool>\d+)C(?P<diameter>\d+(?:\.\d+)?)", line)
            if tool_match is None or Decimal(tool_match.group("diameter")) <= 0:
                raise ValueError(
                    f"Drill file {path.name} has an unsupported tool at line {line_number}"
                )
            defined_tools.add(tool_match.group("tool"))
            continue
        if line.startswith("T"):
            tool_match = re.fullmatch(r"T(?P<tool>\d+)", line)
            if tool_match is None or tool_match.group("tool") not in defined_tools:
                raise ValueError(
                    f"Drill file {path.name} selects an undefined tool at line {line_number}"
                )
            active_tool = tool_match.group("tool")
            continue
        if "G85" in line or line.startswith(("G00", "G01", "M15", "M16")):
            raise ValueError(f"Drill file {path.name} uses a slot or routed-hole command")
        if "X" not in line and "Y" not in line:
            continue
        match = _EXCELLON_HIT.fullmatch(line)
        if match is None:
            raise ValueError(f"Drill file {path.name} has unsupported hit at line {line_number}")
        if active_tool is None:
            raise ValueError(f"Drill file {path.name} has a hit before selecting a drill tool")
        x_nm = _millimeters_to_nm(Decimal(match.group("x")))
        y_nm = _millimeters_to_nm(Decimal(match.group("y")))
        hits.add((x_nm, y_nm))
    return hits


def _millimeters_to_nm(value: Decimal) -> int:
    scaled = value * Decimal(1_000_000)
    integral = scaled.to_integral_value()
    if scaled != integral:
        raise ValueError("Drill coordinates have precision finer than one nanometer")
    return int(integral)


def _assign_nearby_drill(
    point: tuple[int, int],
    drill_hits: set[tuple[int, int]],
    matched_drills: dict[tuple[int, int], tuple[int, int]],
    visited: set[tuple[int, int]],
) -> bool:
    """Find a stable one-to-one coordinate match within the quantization tolerance."""
    candidates = sorted(
        (
            hit
            for hit in drill_hits
            if (point[0] - hit[0]) ** 2 + (point[1] - hit[1]) ** 2 <= _TOLERANCE_NM**2
        ),
        key=lambda hit: ((point[0] - hit[0]) ** 2 + (point[1] - hit[1]) ** 2, hit),
    )
    for hit in candidates:
        if hit in visited:
            continue
        visited.add(hit)
        previous = matched_drills.get(hit)
        if previous is None or _assign_nearby_drill(previous, drill_hits, matched_drills, visited):
            matched_drills[hit] = point
            return True
    return False


def _format_location(point: tuple[int, int]) -> str:
    return f"({point[0] / 1_000_000:.6f}, {point[1] / 1_000_000:.6f}) mm"


def _unsupported(
    kicad_version: str,
    coordinate_origin: Literal["absolute", "plot"],
    message: str,
    *,
    netlist_count: int = 0,
) -> FabricationDrillReview:
    return FabricationDrillReview(
        status="REVIEW",
        kicad_version=kicad_version or "unknown",
        coordinate_origin=coordinate_origin,
        netlist_plated_location_count=netlist_count,
        findings=(
            FabricationDrillFinding(
                code="UNSUPPORTED_EVIDENCE",
                location="fabrication output set",
                message=message,
            ),
        ),
    )
