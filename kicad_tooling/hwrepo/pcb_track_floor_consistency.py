"""Reconcile board-wide native track floors with scoped width ceilings."""

from .pcb_track_width_models import PcbTrackWidthMap, PcbTrackWidthMinimumMap


def validate_track_floor_consistency(
    floor: PcbTrackWidthMinimumMap | None, tracks: PcbTrackWidthMap | None
) -> None:
    """Reject scopes for which no nominal width can satisfy both declarations."""
    if floor is None or tracks is None:
        return
    for rule in tracks.requirements:
        if rule.maximum_width_um is None:
            continue
        maximum_nominal_nm = rule.maximum_width_um * 1000 - (rule.maximum_width_gain_nm or 0)
        if floor.minimum_track_width_nm > maximum_nominal_nm:
            raise ValueError(
                f"Track-width scope {rule.id!r} cannot satisfy the board-wide native width floor"
            )
