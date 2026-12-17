"""Read the bounded KiCad absolute-metric Excellon drill profile."""

import re
from decimal import Decimal
from pathlib import Path
from typing import Literal

_EXCELLON_HIT = re.compile(
    r"^X(?P<x>[+-]?(?:\d+(?:\.\d*)?|\.\d+))Y(?P<y>[+-]?(?:\d+(?:\.\d*)?|\.\d+))$"
)
_Point = tuple[int, int]
_ExcellonTool = tuple[int, int]


def excellon_file_kind(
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
    if "%" not in lines or lines.index(file_functions[0]) > lines.index("%"):
        raise ValueError(f"Drill file {path.name} has a file function outside the header")
    if not file_functions[0].startswith("; #@! TF.FileFunction,"):
        raise ValueError(f"Drill file {path.name} has an unsupported file-function declaration")
    fields = tuple(
        field.strip()
        for field in file_functions[0].split("TF.FileFunction,", maxsplit=1)[1].split(",")
    )
    if (
        len(fields) != 4
        or not fields[1].isdigit()
        or not fields[2].isdigit()
        or int(fields[1]) != 1
        or int(fields[2]) <= int(fields[1])
    ):
        return None
    if fields[0] == "Plated" and fields[3] == "PTH":
        return "plated"
    if fields[0] == "NonPlated" and fields[3] == "NPTH":
        return "unplated"
    return None


def parse_excellon_drills(
    path: Path, *, content: bytes | None = None
) -> dict[_Point, _ExcellonTool]:
    raw_content = path.read_bytes() if content is None else content
    try:
        lines = raw_content.decode("ascii").splitlines()
    except UnicodeError as exc:
        raise ValueError(f"Drill file {path.name} is not ASCII text") from exc
    format_headers = tuple(line for line in lines if "FORMAT=" in line)
    format_header = format_headers[0] if len(format_headers) == 1 else ""
    if (
        not lines
        or lines[0] != "M48"
        or "METRIC" not in lines
        or "G90" not in lines
        or "%" not in lines
        or "M30" not in lines
        or lines.index(format_header) > lines.index("%")
        or not all(token in format_header for token in ("absolute", "metric", "decimal"))
        or any(line in {"G91", "INCH", "ICI,ON"} for line in lines)
    ):
        raise ValueError(f"Drill file {path.name} is outside the supported absolute metric format")
    commands = tuple(
        line.strip() for line in lines if line.strip() and not line.strip().startswith(";")
    )
    if (
        commands.count("M48") != 1
        or commands.count("%") != 1
        or commands.count("M30") != 1
        or commands[-1] != "M30"
        or commands.count("METRIC") != 1
        or commands.count("G90") != 1
        or commands.index("METRIC") > commands.index("%")
        or commands.index("G90") < commands.index("%")
    ):
        raise ValueError(f"Drill file {path.name} has an invalid command sequence")
    hits: dict[_Point, _ExcellonTool] = {}
    defined_tools: dict[str, _ExcellonTool] = {}
    active_tool: _ExcellonTool | None = None
    in_tool_table = True
    for line_number, raw_line in enumerate(lines, start=1):
        line = raw_line.strip()
        if (
            not line
            or line.startswith(";")
            or line in {"M48", "%", "G90", "G05", "M30", "METRIC", "FMAT,2"}
        ):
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
            raise ValueError(
                f"Drill file {path.name} has an unsupported command at line {line_number}"
            )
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
