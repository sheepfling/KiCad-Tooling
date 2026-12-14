"""Recognize the bounded Gerber aperture macro subset emitted by KiCad."""

from __future__ import annotations

import re
from collections.abc import Sequence
from pathlib import Path

from .release_fabrication_copper_regions import GerberInputError

_MACRO_HEADER = re.compile(r"^%AM(?P<name>[A-Za-z][A-Za-z0-9_]*)\*$")
_ROUNDRECT_COMMANDS = (
    "4,1,4,$2,$3,$4,$5,$6,$7,$8,$9,$2,$3,0*",
    "1,1,$1+$1,$2,$3*",
    "1,1,$1+$1,$4,$5*",
    "1,1,$1+$1,$6,$7*",
    "1,1,$1+$1,$8,$9*",
    "20,1,$1+$1,$2,$3,$4,$5,0*",
    "20,1,$1+$1,$4,$5,$6,$7,0*",
    "20,1,$1+$1,$6,$7,$8,$9,0*",
    "20,1,$1+$1,$8,$9,$2,$3,0*",
)
_ROTATED_RECTANGLE_COMMANDS = ("21,1,$1,$2,0,0,$3*",)
_HORIZONTAL_OVAL_COMMANDS = (
    "20,1,$1,$2,$3,$4,$5,0*",
    "1,1,$1,$2,$3*",
    "1,1,$1,$4,$5*",
)


def collect_aperture_macro_definitions(
    lines: Sequence[str], path: Path
) -> tuple[tuple[str, ...], dict[str, bool]]:
    """Remove macro blocks while retaining their line positions and support status."""
    retained = list(lines)
    definitions: dict[str, bool] = {}
    line_index = 0
    while line_index < len(lines):
        header = lines[line_index]
        if not header.startswith("%AM"):
            line_index += 1
            continue
        match = _MACRO_HEADER.fullmatch(header)
        if match is None:
            raise GerberInputError(f"{path.name}:{line_index + 1} has an invalid aperture macro")
        name = match.group("name")
        end_index = next(
            (index for index in range(line_index + 1, len(lines)) if lines[index].endswith("*%")),
            None,
        )
        if end_index is None:
            raise GerberInputError(
                f"{path.name}:{line_index + 1} has an unterminated aperture macro"
            )
        if name in definitions:
            raise GerberInputError(f"{path.name}:{line_index + 1} repeats aperture macro {name}")
        commands = tuple(
            line
            for line in lines[line_index + 1 : end_index + 1]
            if line and not line.startswith("0 ")
        )
        if commands and commands[-1].endswith("*%"):
            commands = (*commands[:-1], commands[-1][:-1])
        definitions[name] = (
            (name == "RoundRect" and commands == _ROUNDRECT_COMMANDS)
            or (name == "RotRect" and commands == _ROTATED_RECTANGLE_COMMANDS)
            or (name == "HorizOval" and commands == _HORIZONTAL_OVAL_COMMANDS)
        )
        for consumed_index in range(line_index, end_index + 1):
            retained[consumed_index] = ""
        line_index = end_index + 1
    return tuple(retained), definitions
