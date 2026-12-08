"""Reachability proof for the source-bound track-width island heuristic."""

from __future__ import annotations

from pathlib import Path

from kicad_tooling.hwrepo.pcb_track_width_islands import short_track_width_island_candidates
from tests.test_pcb_track_width_islands import _chain, _evidence, _options, _snapshot


def track_width_island_rule_ids() -> set[str]:
    """Return rule IDs actually emitted by the host synthetic fault chain."""
    snapshot = _snapshot(*_chain())
    candidates = short_track_width_island_candidates(
        _options(),
        _evidence(snapshot, Path("/synthetic")),
        "a" * 64,
    )
    return {item.rule_id for item in candidates}
