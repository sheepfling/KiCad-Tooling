"""Read bounded IPC-D-356 contacts, unconnected pads, and plated vias."""

from __future__ import annotations

import math
from collections.abc import Sequence
from dataclasses import dataclass
from hashlib import sha256
from importlib import import_module
from pathlib import Path
from typing import Protocol, cast

from .contracts import read_regular_bytes
from .pcb_gerber_x2_errors import IncompleteGerberEvidence
from .pcb_gerber_x2_runtime import require_pcb_gerber_x2_runtime

MAX_IPC356_BYTES = 128 * 1024 * 1024
MAX_IPC356_RECORDS = 500_000


@dataclass(frozen=True, slots=True)
class Ipc356Contact:
    """One connected IPC-D-356 pad or plated-via test record."""

    net: str
    x_mm: float
    y_mm: float
    pad: str | None
    is_via: bool
    has_plated_barrel: bool


@dataclass(frozen=True, slots=True)
class Ipc356Evidence:
    """Parsed connected and explicitly unconnected pads from one exact source file."""

    source_sha256: str
    contacts: tuple[Ipc356Contact, ...]
    unconnected_pads: tuple[str, ...] = ()


class _TestRecord(Protocol):
    net_name: str | None
    is_connected: bool
    ref_des: str | None
    pin: str | None
    is_via: bool
    is_plated: bool | None
    pad_type: object
    x: float
    y: float
    unit: object


class _Netlist(Protocol):
    test_records: Sequence[object]


class _NetlistParser(Protocol):
    @classmethod
    def from_string(cls, data: str, filename: Path | None = None) -> _Netlist: ...


def read_ipc356_contacts(path: Path) -> Ipc356Evidence:
    """Parse connected contacts and exact unconnected-pad records."""
    require_pcb_gerber_x2_runtime()
    try:
        source_bytes = read_regular_bytes(path, maximum=MAX_IPC356_BYTES).content
        source_text = source_bytes.decode("ascii")
    except (OSError, UnicodeError, ValueError) as exc:
        raise IncompleteGerberEvidence("Cannot read bounded IPC-D-356 evidence") from exc
    parser_lines: list[str] = []
    for line_number, line in enumerate(source_text.splitlines(), start=1):
        if line.startswith("027"):
            raise IncompleteGerberEvidence(
                f"IPC-D-356 blind-via continuation record at line {line_number} is unsupported"
            )
        if line.startswith("307"):
            if len(line) != 73 or line[20:26].strip() != "VIA" or line[37] != "P":
                raise IncompleteGerberEvidence(
                    f"IPC-D-356 307 via record at line {line_number} is outside the supported KiCad form"
                )
            # Gerbonara handles the shared contact fields but does not yet parse
            # IPC-D-356A's 307 blind/buried via operation code. Reclassify only
            # this exact plated VIA record for coordinate parsing; native PCB
            # evidence supplies and validates its actual layer transition.
            line = f"317{line[3:]}"
        parser_lines.append(line)
    parser_text = "\n".join(parser_lines)
    try:
        parser = cast(_NetlistParser, import_module("gerbonara.ipc356").Netlist)
        netlist = parser.from_string(parser_text, filename=path)
        mm = import_module("gerbonara.utils").MM
        records = netlist.test_records
        if len(records) > MAX_IPC356_RECORDS:
            raise IncompleteGerberEvidence("IPC-D-356 exceeds the supported record limit")
        contacts: list[Ipc356Contact] = []
        unconnected_pads: list[str] = []
        seen: set[tuple[str, str]] = set()
        for item in records:
            record = cast(_TestRecord, item)
            if record.is_via:
                if not record.is_connected or not record.net_name:
                    raise IncompleteGerberEvidence(
                        "IPC-D-356 via records must identify a connected, named net"
                    )
                if record.is_plated is not True:
                    raise IncompleteGerberEvidence(
                        "IPC-D-356 via records must explicitly identify plated vias"
                    )
                pad = None
                has_plated_barrel = True
                identity = ("via", f"{record.x:.9f}:{record.y:.9f}")
            else:
                if not record.ref_des or not record.pin:
                    raise IncompleteGerberEvidence(
                        "IPC-D-356 pad records need exact reference and pin identities"
                    )
                pad = f"{record.ref_des}.{record.pin}"
                has_plated_barrel = getattr(record.pad_type, "name", "") == "THROUGH_HOLE"
                identity = ("pad", pad.casefold())
            if identity in seen:
                raise IncompleteGerberEvidence("IPC-D-356 contains a duplicate contact identity")
            seen.add(identity)
            if not record.is_connected:
                if record.net_name is not None or pad is None:
                    raise IncompleteGerberEvidence(
                        "IPC-D-356 unconnected records must identify an exact pad without a net"
                    )
                unconnected_pads.append(pad)
                continue
            if not record.net_name:
                raise IncompleteGerberEvidence(
                    "IPC-D-356 connected records must identify a named net"
                )
            x_mm = float(mm.convert_from(record.unit, record.x))
            y_mm = float(mm.convert_from(record.unit, record.y))
            if not math.isfinite(x_mm) or not math.isfinite(y_mm):
                raise IncompleteGerberEvidence("IPC-D-356 contact coordinates are not finite")
            contacts.append(
                Ipc356Contact(
                    net=record.net_name,
                    x_mm=x_mm,
                    y_mm=y_mm,
                    pad=pad,
                    is_via=record.is_via,
                    has_plated_barrel=has_plated_barrel,
                )
            )
    except IncompleteGerberEvidence:
        raise
    except Exception as exc:
        raise IncompleteGerberEvidence("Cannot parse IPC-D-356 contact evidence") from exc
    if not contacts and not unconnected_pads:
        raise IncompleteGerberEvidence("IPC-D-356 has no supported pad or via records")
    return Ipc356Evidence(
        sha256(source_bytes).hexdigest(),
        tuple(contacts),
        tuple(unconnected_pads),
    )
