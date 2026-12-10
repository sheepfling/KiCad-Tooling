"""Read source-bound, full-stack plated Excellon drills for X2 analysis."""

from __future__ import annotations

import math
import re
import warnings
from collections.abc import Iterable, Sequence
from dataclasses import dataclass
from hashlib import sha256
from importlib import import_module
from pathlib import Path
from typing import Protocol, cast

from .contracts import read_regular_bytes
from .pcb_gerber_x2_errors import IncompleteGerberEvidence
from .pcb_gerber_x2_runtime import require_pcb_gerber_x2_runtime

MAX_EXCELLON_BYTES = 128 * 1024 * 1024
_FILE_FUNCTION = re.compile(r"^;[ \t]*#@![ \t]*TF\.FileFunction,([^\r\n]+)$")
_ALLOWED_WARNING = '"G90": G90 header statement found after end of header'


@dataclass(frozen=True, slots=True)
class PlatedDrillHit:
    """One round plated through-hole drill hit in millimetres."""

    x_mm: float
    y_mm: float
    diameter_mm: float


@dataclass(frozen=True, slots=True)
class PlatedDrillEvidence:
    """Bounded Excellon hits attributed to one exact full-stack PTH file."""

    source_sha256: str
    file_function: tuple[str, ...]
    hits: tuple[PlatedDrillHit, ...]


class _Flash(Protocol):
    x: float
    y: float
    unit: object
    tool: _Tool


class _Tool(Protocol):
    diameter: float
    unit: object


class _Excellon(Protocol):
    objects: Sequence[object]

    def slots(self) -> Iterable[object]: ...


class _ExcellonParser(Protocol):
    @classmethod
    def from_string(
        cls, data: str, filename: Path | None = None, plated: bool | None = None
    ) -> _Excellon: ...


def _file_function(source_text: str, copper_layer_count: int) -> tuple[str, ...]:
    values = tuple(
        match.group(1).strip()
        for line in source_text.splitlines()
        if (match := _FILE_FUNCTION.fullmatch(line)) is not None
    )
    if len(values) != 1:
        raise IncompleteGerberEvidence("Plated Excellon evidence needs one exact FileFunction")
    fields = tuple(values[0].split(","))
    if len(fields) != 4 or fields[0] != "Plated":
        raise IncompleteGerberEvidence("Plated Excellon FileFunction fields are unsupported")
    kind = fields[3]
    if kind == "PTH":
        expected = ("Plated", "1", str(copper_layer_count), "PTH")
        if fields != expected:
            raise IncompleteGerberEvidence(
                "Plated Excellon evidence must declare one full-stack PTH FileFunction"
            )
        return expected
    if kind not in {"Blind", "Buried", "Micro"}:
        raise IncompleteGerberEvidence("Partial-stack plated Excellon kind is unsupported")
    try:
        start, end = int(fields[1]), int(fields[2])
    except ValueError as exc:
        raise IncompleteGerberEvidence("Partial-stack Excellon layer indexes are invalid") from exc
    if not 1 <= start < end <= copper_layer_count:
        raise IncompleteGerberEvidence("Partial-stack Excellon span is outside the copper stack")
    outer = {1, copper_layer_count}
    endpoints = {start, end}
    if kind == "Blind" and len(endpoints & outer) != 1:
        raise IncompleteGerberEvidence("Blind Excellon span must reach one board side")
    if kind == "Buried" and endpoints & outer:
        raise IncompleteGerberEvidence("Buried Excellon span must remain inside the board stack")
    if kind == "Micro" and end - start != 1:
        raise IncompleteGerberEvidence("Microvia Excellon span must connect adjacent layers")
    return fields


def read_plated_drill(path: Path, copper_layer_count: int) -> PlatedDrillEvidence:
    """Parse positive round plated hits from one validated drill span file."""
    if copper_layer_count < 2:
        raise IncompleteGerberEvidence("A plated through-hole span needs at least two layers")
    require_pcb_gerber_x2_runtime()
    try:
        source_bytes = read_regular_bytes(path, maximum=MAX_EXCELLON_BYTES).content
        source_text = source_bytes.decode("ascii")
    except (OSError, UnicodeError, ValueError) as exc:
        raise IncompleteGerberEvidence("Cannot read bounded plated Excellon evidence") from exc
    function = _file_function(source_text, copper_layer_count)

    try:
        parser = cast(_ExcellonParser, import_module("gerbonara").ExcellonFile)
        with warnings.catch_warnings(record=True) as captured:
            warnings.simplefilter("always")
            drill = parser.from_string(source_text, filename=path, plated=True)
    except Exception as exc:
        raise IncompleteGerberEvidence("Cannot parse plated Excellon evidence") from exc
    if any(
        warning.category is not SyntaxWarning or _ALLOWED_WARNING not in str(warning.message)
        for warning in captured
    ):
        raise IncompleteGerberEvidence("Excellon parser emitted an unsupported warning")
    try:
        if any(True for _ in drill.slots()):
            raise IncompleteGerberEvidence("Slotted plated drills are unsupported")
        mm = import_module("gerbonara.utils").MM
        hits: list[PlatedDrillHit] = []
        for item in drill.objects:
            if type(item).__name__ != "Flash":
                raise IncompleteGerberEvidence("Non-round plated drill spans are unsupported")
            flash = cast(_Flash, item)
            x_mm = float(mm.convert_from(flash.unit, flash.x))
            y_mm = float(mm.convert_from(flash.unit, flash.y))
            diameter_mm = float(mm.convert_from(flash.tool.unit, flash.tool.diameter))
            if not all(math.isfinite(value) for value in (x_mm, y_mm, diameter_mm)):
                raise IncompleteGerberEvidence("Plated drill coordinates are not finite")
            if diameter_mm <= 0:
                raise IncompleteGerberEvidence("Plated drill diameter must be positive")
            hits.append(PlatedDrillHit(x_mm, y_mm, diameter_mm))
    except IncompleteGerberEvidence:
        raise
    except Exception as exc:
        raise IncompleteGerberEvidence("Cannot interpret plated Excellon coordinates") from exc

    return PlatedDrillEvidence(
        source_sha256=sha256(source_bytes).hexdigest(),
        file_function=function,
        hits=tuple(hits),
    )


def read_full_stack_plated_drill(path: Path, copper_layer_count: int) -> PlatedDrillEvidence:
    """Parse round hits from the exact board-wide PTH drill file."""
    evidence = read_plated_drill(path, copper_layer_count)
    expected = ("Plated", "1", str(copper_layer_count), "PTH")
    if evidence.file_function != expected:
        raise IncompleteGerberEvidence(
            "Plated Excellon evidence must declare one full-stack PTH FileFunction"
        )
    return evidence
