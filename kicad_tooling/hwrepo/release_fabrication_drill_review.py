"""Compare supported IPC-D-356 drill locations with exported Excellon hits."""

from __future__ import annotations

import re
from collections.abc import Iterable
from decimal import Decimal, InvalidOperation
from pathlib import Path
from typing import Literal

from .fabrication_evidence_capture import (
    CapturedFabricationInputs,
    capture_fabrication_inputs,
)
from .release_fabrication_models import FabricationDrillFinding, FabricationDrillReview
from .release_ipcd356 import parse_ipcd356

SUPPORTED_KICAD_VERSIONS = frozenset({"10.0.0", "10.0.5"})
_EXCELLON_HIT = re.compile(
    r"^X(?P<x>[+-]?(?:\d+(?:\.\d*)?|\.\d+))Y(?P<y>[+-]?(?:\d+(?:\.\d*)?|\.\d+))$"
)
_TOLERANCE_NM = 5_000
_D356_DIAMETER_QUANTUM_NM = 2_540
_D356_DIAMETER_ROUNDING_NM = _D356_DIAMETER_QUANTUM_NM // 2

_Point = tuple[int, int]
_ExcellonTool = tuple[int, int]


def review_plated_drill_locations(
    d356_path: Path,
    drill_paths: Iterable[Path],
    *,
    kicad_version: str,
    coordinate_origin: Literal["absolute", "plot"],
    assembly_variant: str | None = None,
    _captured: CapturedFabricationInputs | None = None,
) -> FabricationDrillReview:
    """Review supported IPC-D-356 drill locations and sizes against Excellon."""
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
        captured = _captured or capture_fabrication_inputs(d356_path, (), drill_paths)
        if captured.d356 is None:
            raise ValueError("IPC-D-356 source was not captured")
        netlist_plated, netlist_unplated = _parse_d356_drill_locations(
            captured.d356.path, content=captured.d356.content
        )
        classified_files = tuple(
            (file, _drill_file_kind(file.path, content=file.content)) for file in captured.drills
        )
        unknown_files = tuple(file for file, kind in classified_files if kind is None)
        if unknown_files:
            captured.assert_unchanged()
            return _unsupported(
                kicad_version,
                coordinate_origin,
                "An Excellon file has no supported KiCad PTH or NPTH file-function header.",
                netlist_count=len(netlist_plated),
                netlist_unplated_count=len(netlist_unplated),
            )
        plated_files = tuple(file for file, kind in classified_files if kind == "plated")
        unplated_files = tuple(file for file, kind in classified_files if kind == "unplated")
        if not plated_files:
            captured.assert_unchanged()
            return _unsupported(
                kicad_version,
                coordinate_origin,
                "No plated Excellon file with a KiCad plated PTH file-function header was found.",
                netlist_count=len(netlist_plated),
                netlist_unplated_count=len(netlist_unplated),
            )
        plated_drill_hits: dict[_Point, _ExcellonTool] = {}
        for file in plated_files:
            _merge_drill_hits(
                plated_drill_hits,
                _parse_excellon_drills(file.path, content=file.content),
                file.name,
            )
        unplated_drill_hits: dict[_Point, _ExcellonTool] = {}
        for file in unplated_files:
            _merge_drill_hits(
                unplated_drill_hits,
                _parse_excellon_drills(file.path, content=file.content),
                file.name,
            )
        if plated_drill_hits.keys() & unplated_drill_hits.keys():
            raise ValueError("Plated and unplated drill files repeat a location")
    except OSError as exc:
        return _unsupported(
            kicad_version,
            coordinate_origin,
            f"Fabrication evidence could not be read ({type(exc).__name__}).",
        )
    except (UnicodeError, InvalidOperation, ValueError) as exc:
        return _unsupported(kicad_version, coordinate_origin, str(exc))

    captured.assert_unchanged()

    missing_plated, unexpected_plated, matched_plated = _compare_locations(
        netlist_plated, plated_drill_hits
    )
    missing_unplated, unexpected_unplated, matched_unplated = _compare_locations(
        netlist_unplated, unplated_drill_hits
    )
    if netlist_unplated and not unplated_files:
        missing_unplated_evidence = True
        missing_unplated = ()
        matched_unplated = ()
    else:
        missing_unplated_evidence = False
    if (
        not netlist_plated
        and not plated_drill_hits
        and not netlist_unplated
        and not unplated_drill_hits
    ):
        return _unsupported(
            kicad_version,
            coordinate_origin,
            "No supported drill locations were available for a positive comparison.",
        )
    findings = [
        FabricationDrillFinding(
            code="MISSING_PLATED_DRILL",
            location=_format_location(point),
            message="IPC-D-356 lists a plated through location without a nearby plated drill hit.",
        )
        for point in missing_plated
    ]
    findings.extend(
        FabricationDrillFinding(
            code="UNEXPECTED_PLATED_DRILL",
            location=_format_location(point),
            message="The plated drill output has a hit with no nearby IPC-D-356 plated location.",
        )
        for point in unexpected_plated
    )
    findings.extend(
        FabricationDrillFinding(
            code="MISSING_UNPLATED_DRILL",
            location=_format_location(point),
            message="IPC-D-356 lists an unplated tooling location without a nearby NPTH drill hit.",
        )
        for point in missing_unplated
    )
    findings.extend(
        FabricationDrillFinding(
            code="UNEXPECTED_UNPLATED_DRILL",
            location=_format_location(point),
            message="The NPTH drill output has a hit with no nearby IPC-D-356 tooling location.",
        )
        for point in unexpected_unplated
    )
    findings.extend(_size_mismatch_findings(netlist_plated, plated_drill_hits, matched_plated))
    findings.extend(
        _size_mismatch_findings(netlist_unplated, unplated_drill_hits, matched_unplated)
    )
    if missing_unplated_evidence:
        findings.append(
            FabricationDrillFinding(
                code="UNSUPPORTED_EVIDENCE",
                location="non-plated drill output",
                message=(
                    "IPC-D-356 lists unplated tooling locations but no KiCad NPTH Excellon "
                    "file-function output was supplied."
                ),
            )
        )
    captured.assert_unchanged()
    return FabricationDrillReview(
        status="REVIEW" if findings else "MATCHED",
        kicad_version=kicad_version,
        coordinate_origin=coordinate_origin,
        tolerance_nm=_TOLERANCE_NM,
        netlist_plated_location_count=len(netlist_plated),
        plated_drill_hit_count=len(plated_drill_hits),
        netlist_unplated_location_count=len(netlist_unplated),
        unplated_drill_hit_count=len(unplated_drill_hits),
        matched_location_count=len(matched_plated) + len(matched_unplated),
        findings=tuple(findings),
    )


def review_captured_fabrication_drill_locations(
    evidence: CapturedFabricationInputs,
    *,
    kicad_version: str,
    coordinate_origin: Literal["absolute", "plot"],
    assembly_variant: str | None = None,
) -> FabricationDrillReview:
    """Review the exact Excellon and IPC-D-356 bytes held by one capture."""
    if evidence.d356 is None:
        return _unsupported(kicad_version, coordinate_origin, "IPC-D-356 source was not captured")
    return review_plated_drill_locations(
        evidence.d356.path,
        (file.path for file in evidence.drills),
        kicad_version=kicad_version,
        coordinate_origin=coordinate_origin,
        assembly_variant=assembly_variant,
        _captured=evidence,
    )


def _parse_d356_drill_locations(
    path: Path, *, content: bytes | None = None
) -> tuple[dict[_Point, int], dict[_Point, int]]:
    plated_points: dict[_Point, int] = {}
    unplated_points: dict[_Point, int] = {}
    for line_number, record in enumerate(parse_ipcd356(path, content=content), start=1):
        if record.drill_diameter_nm is None:
            continue
        if record.code == "327":
            raise ValueError(
                f"IPC-D-356 surface feature with a drill at line {line_number} is unsupported"
            )
        expected_plating = "P" if record.code in {"307", "317"} else "U"
        if record.plating != expected_plating:
            raise ValueError(
                f"IPC-D-356 record {record.code} at line {line_number} has an inconsistent "
                "plating code"
            )
        if record.point_nm is None:
            raise ValueError(
                f"IPC-D-356 drill record at line {line_number} has no supported coordinates"
            )
        if record.code in {"307", "317"}:
            _record_d356_diameter(
                plated_points, record.point_nm, record.drill_diameter_nm, line_number
            )
        else:
            _record_d356_diameter(
                unplated_points, record.point_nm, record.drill_diameter_nm, line_number
            )
    return plated_points, unplated_points


def _drill_file_kind(
    path: Path, *, content: bytes | None = None
) -> Literal["plated", "unplated"] | None:
    try:
        raw_content = path.read_bytes() if content is None else content
        lines = raw_content.decode("ascii").splitlines()
    except UnicodeError as exc:
        raise ValueError(f"Drill file {path.name} is not ASCII text") from exc
    file_functions = tuple(line for line in lines if "TF.FileFunction," in line)
    if not file_functions:
        return None
    if len(file_functions) != 1:
        raise ValueError(f"Drill file {path.name} has multiple file-function declarations")
    fields = tuple(
        field.strip()
        for field in file_functions[0].split("TF.FileFunction,", maxsplit=1)[1].split(",")
    )
    if fields[0] == "Plated" and fields[-1] == "PTH":
        return "plated"
    if fields[0] == "NonPlated" and fields[-1] == "NPTH":
        return "unplated"
    return None


def _record_d356_diameter(
    locations: dict[_Point, int], point: _Point, diameter_nm: int, line_number: int
) -> None:
    previous = locations.get(point)
    if previous is not None and previous != diameter_nm:
        raise ValueError(
            f"IPC-D-356 drill records at line {line_number} give one location conflicting sizes"
        )
    locations[point] = diameter_nm


def _parse_excellon_drills(
    path: Path, *, content: bytes | None = None
) -> dict[_Point, _ExcellonTool]:
    raw_content = path.read_bytes() if content is None else content
    try:
        lines = raw_content.decode("ascii").splitlines()
    except UnicodeError as exc:
        raise ValueError(f"Drill file {path.name} is not ASCII text") from exc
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
    hits: dict[_Point, _ExcellonTool] = {}
    defined_tools: dict[str, _ExcellonTool] = {}
    active_tool: _ExcellonTool | None = None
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
            diameter_text = tool_match.group("diameter")
            diameter_nm = _millimeters_to_nm(Decimal(diameter_text))
            if diameter_nm <= 0:
                raise ValueError(
                    f"Drill file {path.name} has a zero-diameter tool at line {line_number}"
                )
            tool = (
                diameter_nm,
                _millimeter_rounding_tolerance_nm(diameter_text),
            )
            tool_number = tool_match.group("tool")
            previous_tool = defined_tools.get(tool_number)
            if previous_tool is not None and previous_tool != tool:
                raise ValueError(
                    f"Drill file {path.name} redefines tool {tool_number} at line {line_number}"
                )
            defined_tools[tool_number] = tool
            continue
        if line.startswith("T"):
            tool_match = re.fullmatch(r"T(?P<tool>\d+)", line)
            if tool_match is None or tool_match.group("tool") not in defined_tools:
                raise ValueError(
                    f"Drill file {path.name} selects an undefined tool at line {line_number}"
                )
            active_tool = defined_tools[tool_match.group("tool")]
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
        point = (x_nm, y_nm)
        previous_hit = hits.get(point)
        if previous_hit is not None:
            raise ValueError(f"Drill file {path.name} repeats a drill location")
        hits[point] = active_tool
    return hits


def _millimeter_rounding_tolerance_nm(value: str) -> int:
    decimal_places = len(value.partition(".")[2])
    if decimal_places >= 6:
        return 1
    resolution_nm = 10 ** (6 - decimal_places)
    return (resolution_nm + 1) // 2


def _millimeters_to_nm(value: Decimal) -> int:
    scaled = value * Decimal(1_000_000)
    integral = scaled.to_integral_value()
    if scaled != integral:
        raise ValueError("Excellon drill values have precision finer than one nanometer")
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


def _compare_locations(
    netlist_points: dict[_Point, int], drill_hits: dict[_Point, _ExcellonTool]
) -> tuple[tuple[_Point, ...], tuple[_Point, ...], tuple[tuple[_Point, _Point], ...]]:
    drill_points = set(drill_hits)
    matched_drills: dict[_Point, _Point] = {}
    missing: list[_Point] = []
    for point in sorted(netlist_points):
        if not _assign_nearby_drill(point, drill_points, matched_drills, set()):
            missing.append(point)
    unexpected = tuple(sorted(drill_points - set(matched_drills)))
    matches = tuple(
        sorted(
            (netlist_point, drill_point) for drill_point, netlist_point in matched_drills.items()
        )
    )
    return tuple(missing), unexpected, matches


def _merge_drill_hits(
    destination: dict[_Point, _ExcellonTool],
    incoming: dict[_Point, _ExcellonTool],
    file_name: str,
) -> None:
    for point, tool in incoming.items():
        previous = destination.get(point)
        if previous is not None:
            raise ValueError(f"Drill file {file_name} repeats a location from another file")
        destination[point] = tool


def _size_mismatch_findings(
    netlist_points: dict[_Point, int],
    drill_hits: dict[_Point, _ExcellonTool],
    matches: tuple[tuple[_Point, _Point], ...],
) -> tuple[FabricationDrillFinding, ...]:
    findings: list[FabricationDrillFinding] = []
    for netlist_point, drill_point in matches:
        d356_diameter_nm = netlist_points[netlist_point]
        excellon_diameter_nm, excellon_tolerance_nm = drill_hits[drill_point]
        tolerance_nm = _D356_DIAMETER_ROUNDING_NM + excellon_tolerance_nm
        if abs(d356_diameter_nm - excellon_diameter_nm) <= tolerance_nm:
            continue
        findings.append(
            FabricationDrillFinding(
                code="DRILL_SIZE_MISMATCH",
                location=_format_location(netlist_point),
                message=(
                    f"IPC-D-356 drill diameter {d356_diameter_nm} nm differs from Excellon "
                    f"tool diameter {excellon_diameter_nm} nm by more than the {tolerance_nm} nm "
                    "quantization tolerance."
                ),
                d356_drill_diameter_nm=d356_diameter_nm,
                excellon_tool_diameter_nm=excellon_diameter_nm,
                diameter_tolerance_nm=tolerance_nm,
            )
        )
    return tuple(findings)


def _format_location(point: tuple[int, int]) -> str:
    return f"({point[0] / 1_000_000:.6f}, {point[1] / 1_000_000:.6f}) mm"


def _unsupported(
    kicad_version: str,
    coordinate_origin: Literal["absolute", "plot"],
    message: str,
    *,
    netlist_count: int = 0,
    netlist_unplated_count: int = 0,
) -> FabricationDrillReview:
    return FabricationDrillReview(
        status="REVIEW",
        kicad_version=kicad_version or "unknown",
        coordinate_origin=coordinate_origin,
        netlist_plated_location_count=netlist_count,
        netlist_unplated_location_count=netlist_unplated_count,
        findings=(
            FabricationDrillFinding(
                code="UNSUPPORTED_EVIDENCE",
                location="fabrication output set",
                message=message,
            ),
        ),
    )
