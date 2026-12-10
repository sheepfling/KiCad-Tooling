"""Persist typed PCB snapshots without erasing explicit absence evidence."""

from __future__ import annotations

from pathlib import Path

from .pcb_connectivity_snapshot import PcbConnectivitySnapshot


def write_pcb_connectivity_snapshot(path: Path, snapshot: PcbConnectivitySnapshot) -> None:
    """Write every field, including required null probe-request hashes."""
    path.write_text(
        snapshot.model_dump_json(by_alias=True, indent=2, exclude_none=False) + "\n",
        encoding="utf-8",
    )
