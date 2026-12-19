"""Find single-track native contacts between a capacitor return pad and a via."""

from .pcb_connectivity_snapshot import PcbConnectivitySnapshot


def direct_return_via_tracks(
    snapshot: PcbConnectivitySnapshot,
    pad: str,
    max_length_um: int | None = None,
    mounting_side: str | None = None,
    min_width_um: int | None = None,
) -> dict[str, tuple[str, int, int]]:
    """Map via identities to a directly contacting track UUID and squared length.

    A track endpoint must contact the mapped pad and the via must contact an
    endpoint of that same track. Multi-track routes and zone paths are excluded.
    """
    if int(snapshot.schema_version) < 8:
        return {}
    result: dict[str, tuple[str, int, int]] = {}
    for track in snapshot.tracks:
        if mounting_side is not None and track.layer.casefold() != mounting_side.casefold():
            continue
        if min_width_um is not None and track.width_nm < min_width_um * 1000:
            continue
        if track.geometry_kind == "segment":
            length_squared = sum(
                (a - b) ** 2 for a, b in zip(track.start_nm, track.end_nm, strict=True)
            )
        elif track.geometry_kind == "arc" and track.arc_length_nm is not None:
            length_squared = track.arc_length_nm**2
        else:
            continue
        if max_length_um is not None and length_squared > (max_length_um * 1000) ** 2:
            continue
        for pads, opposite_vias in (
            (track.start_pads, track.end_vias),
            (track.end_pads, track.start_vias),
        ):
            if pad.casefold() not in {reference.casefold() for reference in pads}:
                continue
            for via in opposite_vias:
                existing = result.get(via)
                if existing is None or (length_squared, track.uuid) < (existing[1], existing[0]):
                    result[via] = (track.uuid, length_squared, track.width_nm)
    return result
