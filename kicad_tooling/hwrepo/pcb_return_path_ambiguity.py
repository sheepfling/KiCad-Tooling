"""Identify logical stacked pads that cannot prove one physical return path."""

from __future__ import annotations

from .pcb_connectivity_snapshot import PcbConnectivitySnapshot
from .pcb_pad_union_find import PcbPadUnionFind


def ambiguous_return_components(
    snapshot: PcbConnectivitySnapshot,
    copper: PcbPadUnionFind,
    endpoints: tuple[str, ...],
) -> tuple[str, ...]:
    """Find stacked pad identities in the endpoint copper components.

    Native evidence combines same-number physical pads into one logical pad.
    Distinct centers may belong to disconnected copper, and legacy snapshots
    may omit centers. Neither establishes a continuous physical path.
    """
    roots = {copper.find(pad) for pad in endpoints if copper.find(pad)}
    return tuple(
        sorted(
            (
                pad.pad
                for pad in snapshot.pads
                if (len(pad.positions_nm) != 1 or pad.physical_count != 1)
                and copper.find(pad.pad) in roots
            ),
            key=str.casefold,
        )
    )
