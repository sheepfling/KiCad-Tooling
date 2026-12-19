"""Find single-track native contacts between a capacitor return pad and a via."""

from .pcb_connectivity_snapshot import PcbConnectivitySnapshot


def direct_return_via_tracks(snapshot: PcbConnectivitySnapshot, pad: str) -> dict[str, str]:
    """Map via identities to a deterministic directly contacting track UUID.

    A track endpoint must contact the mapped pad and the via must contact an
    endpoint of that same track. Multi-track routes and zone paths are excluded.
    """
    if int(snapshot.schema_version) < 8:
        return {}
    result: dict[str, str] = {}
    for track in snapshot.tracks:
        for pads, opposite_vias in (
            (track.start_pads, track.end_vias),
            (track.end_pads, track.start_vias),
        ):
            if pad.casefold() not in {reference.casefold() for reference in pads}:
                continue
            for via in opposite_vias:
                result[via] = min(track.uuid, result.get(via, track.uuid))
    return result
