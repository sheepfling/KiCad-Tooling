"""Read native PCB footprint and pad declarations for test access review."""

from __future__ import annotations

from dataclasses import dataclass
from pathlib import Path

from . import kicad_sexpr as sx


@dataclass(frozen=True, slots=True)
class BoardPad:
    number: str
    net: str | None
    layers: frozenset[str]


@dataclass(frozen=True, slots=True)
class BoardFootprint:
    identity: str
    dnp: bool
    pads: dict[str, tuple[BoardPad, ...]]


def exposed_outer_sides(pads: tuple[BoardPad, ...]) -> tuple[str, ...]:
    """Return outer pad sides with both copper and solder-mask declarations."""
    sides: set[str] = set()
    for pad in pads:
        layers = {layer.casefold() for layer in pad.layers}
        if ("f.cu" in layers or "*.cu" in layers) and ("f.mask" in layers or "*.mask" in layers):
            sides.add("front")
        if ("b.cu" in layers or "*.cu" in layers) and ("b.mask" in layers or "*.mask" in layers):
            sides.add("back")
    return tuple(side for side in ("front", "back") if side in sides)


def board_footprints(path: Path) -> dict[str, BoardFootprint]:
    """Read only KiCad 10 board footprints and pad net/mask declarations."""
    source = path.read_text(encoding="utf-8")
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

    footprints: dict[str, BoardFootprint] = {}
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
        if not reference or reference.casefold() in footprints:
            raise ValueError("PCB footprint has no reference or duplicates another footprint")

        grouped_pads: dict[str, list[BoardPad]] = {}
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
            grouped_pads.setdefault(number, []).append(
                BoardPad(number=number, net=net, layers=frozenset(layer_atoms[1:]))
            )
        attr = sx.sexpr_nodes(source, span, "attr")
        if len(attr) > 1:
            raise ValueError(f"{reference}: duplicate PCB footprint attributes")
        attributes: set[str] = set(sx.sexpr_atoms(source, attr[0])[1:]) if attr else set()
        dnp_property = next(
            (value.casefold() for key, value in properties.items() if key.casefold() == "dnp"),
            "",
        )
        dnp = "dnp" in attributes or dnp_property in {"yes", "true", "1"}
        footprints[reference.casefold()] = BoardFootprint(
            identity=header[1],
            dnp=dnp,
            pads={number: tuple(items) for number, items in grouped_pads.items()},
        )
    return footprints
