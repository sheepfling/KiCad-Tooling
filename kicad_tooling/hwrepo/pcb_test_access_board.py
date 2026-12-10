"""Capture and parse the exact PCB source used by test-access checks."""

from __future__ import annotations

from dataclasses import dataclass
from pathlib import Path
from typing import TypeAlias

from . import kicad_sexpr as sx
from .contracts import read_regular_bytes
from .evidence import digest_bytes
from .model_primitives import Digest


@dataclass(frozen=True, slots=True)
class PcbTestAccessPad:
    """One placed PCB pad's net and declared copper/mask layers."""

    number: str
    net: str | None
    layers: frozenset[str]


@dataclass(frozen=True, slots=True)
class PcbTestAccessFootprint:
    """One footprint identity and its placed pads, parsed from captured bytes."""

    reference: str
    identity: str
    dnp: bool
    pads: tuple[PcbTestAccessPad, ...]


@dataclass(frozen=True, slots=True)
class PcbTestAccessBoardCapture:
    """Stable regular-file bytes and digest for one project PCB source."""

    path: Path
    sha256: Digest
    content: bytes


@dataclass(frozen=True, slots=True)
class PcbTestAccessBoardSource:
    """Parsed board footprints bound to the digest of their captured source."""

    path: Path
    sha256: Digest
    footprints: tuple[PcbTestAccessFootprint, ...]


@dataclass(frozen=True, slots=True)
class PcbTestAccessBoardUnavailable:
    """A PCB source that could not be captured or parsed for test-access checks."""

    path: Path
    detail: str
    sha256: Digest | None = None


PcbTestAccessBoardRead: TypeAlias = PcbTestAccessBoardCapture | PcbTestAccessBoardUnavailable
PcbTestAccessBoardParse: TypeAlias = PcbTestAccessBoardSource | PcbTestAccessBoardUnavailable


def capture_pcb_test_access_board(path: Path) -> PcbTestAccessBoardRead:
    """Read one stable regular PCB file and retain its exact bytes and digest."""
    try:
        captured = read_regular_bytes(path)
    except (OSError, ValueError) as exc:
        return PcbTestAccessBoardUnavailable(path=path, detail=str(exc))
    return PcbTestAccessBoardCapture(
        path=path,
        sha256=digest_bytes(captured.content),
        content=captured.content,
    )


def parse_pcb_test_access_board(capture: PcbTestAccessBoardRead) -> PcbTestAccessBoardParse:
    """Parse footprints from one captured board without reopening its source path."""
    if isinstance(capture, PcbTestAccessBoardUnavailable):
        return capture
    try:
        source = capture.content.decode("utf-8")
        roots = sx.sexpr_children(source, 0, len(source))
        if len(roots) != 1 or sx.sexpr_atoms(source, roots[0])[:1] != ("kicad_pcb",):
            raise ValueError("PCB source does not have one native kicad_pcb root")
        root = roots[0]
        net_ids: dict[str, str] = {}
        for span in sx.sexpr_nodes(source, root, "net"):
            atoms = sx.sexpr_atoms(source, span)
            if len(atoms) != 3 or not atoms[1].isdigit() or atoms[1] in net_ids:
                raise ValueError("PCB source contains a malformed or duplicate net identity")
            net_ids[atoms[1]] = atoms[2]

        footprints: list[PcbTestAccessFootprint] = []
        references: set[str] = set()
        for span in sx.sexpr_nodes(source, root, "footprint"):
            header = sx.sexpr_atoms(source, span)
            if len(header) != 2:
                raise ValueError("PCB footprint has no exact library identity")
            properties: dict[str, str] = {}
            for property_span in sx.sexpr_nodes(source, span, "property"):
                atoms = sx.sexpr_atoms(source, property_span)
                if len(atoms) != 3 or atoms[1] in properties:
                    raise ValueError("PCB footprint has malformed or duplicate properties")
                properties[atoms[1]] = atoms[2]
            reference = properties.get("Reference")
            if not reference:
                legacy = tuple(
                    item
                    for item in sx.sexpr_nodes(source, span, "fp_text")
                    if sx.sexpr_atoms(source, item)[:2] == ("fp_text", "reference")
                )
                if len(legacy) == 1:
                    atoms = sx.sexpr_atoms(source, legacy[0])
                    reference = atoms[2] if len(atoms) >= 3 else None
                elif len(legacy) > 1:
                    raise ValueError("PCB footprint has duplicate legacy reference text")
            if not reference or reference.casefold() in references:
                raise ValueError("PCB footprint has no reference or duplicates another footprint")
            references.add(reference.casefold())

            pads: list[PcbTestAccessPad] = []
            for pad_span in sx.sexpr_nodes(source, span, "pad"):
                pad_header = sx.sexpr_atoms(source, pad_span)
                if len(pad_header) < 3:
                    raise ValueError(f"{reference}: malformed PCB pad")
                number = pad_header[1]
                net_nodes = sx.sexpr_nodes(source, pad_span, "net")
                if len(net_nodes) > 1:
                    raise ValueError(f"{reference}.{number}: duplicate pad net assignments")
                net: str | None = None
                if net_nodes:
                    net_atoms = sx.sexpr_atoms(source, net_nodes[0])
                    if len(net_atoms) != 3 or not net_atoms[1].isdigit():
                        raise ValueError(f"{reference}.{number}: malformed pad net assignment")
                    if net_ids.get(net_atoms[1]) != net_atoms[2]:
                        raise ValueError(
                            f"{reference}.{number}: pad net identity differs from board net table"
                        )
                    net = net_atoms[2]
                layer_nodes = sx.sexpr_nodes(source, pad_span, "layers")
                if len(layer_nodes) != 1:
                    raise ValueError(f"{reference}.{number}: expected one pad layer declaration")
                layer_atoms = sx.sexpr_atoms(source, layer_nodes[0])
                if len(layer_atoms) < 2:
                    raise ValueError(f"{reference}.{number}: pad has no assigned layers")
                pads.append(
                    PcbTestAccessPad(number=number, net=net, layers=frozenset(layer_atoms[1:]))
                )

            attr = sx.sexpr_nodes(source, span, "attr")
            if len(attr) > 1:
                raise ValueError(f"{reference}: duplicate PCB footprint attributes")
            attributes: set[str] = set(sx.sexpr_atoms(source, attr[0])[1:]) if attr else set()
            dnp_property = next(
                (value.casefold() for key, value in properties.items() if key.casefold() == "dnp"),
                "",
            )
            footprints.append(
                PcbTestAccessFootprint(
                    reference=reference,
                    identity=header[1],
                    dnp="dnp" in attributes or dnp_property in {"yes", "true", "1"},
                    pads=tuple(pads),
                )
            )
    except (UnicodeError, ValueError) as exc:
        return PcbTestAccessBoardUnavailable(
            path=capture.path,
            detail=str(exc),
            sha256=capture.sha256,
        )

    return PcbTestAccessBoardSource(
        path=capture.path,
        sha256=capture.sha256,
        footprints=tuple(footprints),
    )
