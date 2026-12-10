"""Canonical deterministic finding construction for exported-copper checks."""

from __future__ import annotations

from .pcb_gerber_x2_topology_models import (
    PcbGerberX2FindingCode,
    PcbGerberX2TopologyFinding,
)


def make_topology_finding(
    code: PcbGerberX2FindingCode,
    summary: str,
    *,
    evidence: tuple[str, ...],
    nets: tuple[str, ...] = (),
    layers: tuple[str, ...] = (),
    contacts: tuple[str, ...] = (),
) -> PcbGerberX2TopologyFinding:
    """Create one stable REVIEW finding with normalized evidence fields."""
    return PcbGerberX2TopologyFinding(
        code=code,
        severity="REVIEW",
        summary=summary,
        nets=tuple(sorted(set(nets), key=str.casefold)),
        layers=tuple(sorted(set(layers), key=str.casefold)),
        contacts=tuple(sorted(set(contacts), key=str.casefold)),
        evidence_sha256=tuple(sorted(set(evidence))),
    )
