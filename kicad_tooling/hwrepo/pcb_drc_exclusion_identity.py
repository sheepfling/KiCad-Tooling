"""Bounded identity comparison for saved PCB DRC exclusions and native findings."""

from __future__ import annotations

import re
from dataclasses import dataclass

from .native_drc_findings import NativeDrcFinding
from .pcb_drc_project_settings import PcbDrcExclusion

_UUID = re.compile(r"[0-9a-fA-F]{8}(?:-[0-9a-fA-F]{4}){3}-[0-9a-fA-F]{12}\Z")
_INTEGER = re.compile(r"-?[0-9]+\Z")
_SPECIAL = frozenset(
    {
        "unconnected_items",
        "starved_thermal",
        "copper_sliver",
        "generic_warning",
        "generic_error",
        "unresolved_variable",
    }
)


@dataclass(frozen=True, slots=True)
class DrcExclusionItemIdentity:
    """A serialized ordinary marker's rule, position and two item IDs."""

    rule: str
    x_nm: int
    y_nm: int
    item_uuids: tuple[str, str]


def ordinary_drc_exclusion_identity(exclusion: PcbDrcExclusion) -> DrcExclusionItemIdentity | None:
    """Decode the ordinary KiCad 10 marker form, leaving special forms unsupported."""
    parts = exclusion.marker.split("|")
    if (
        len(parts) != 5
        or not parts[0]
        or parts[0] in _SPECIAL
        or not all(_INTEGER.fullmatch(value) for value in parts[1:3])
        or not all(_UUID.fullmatch(value) for value in parts[3:5])
    ):
        return None
    return DrcExclusionItemIdentity(
        parts[0], int(parts[1]), int(parts[2]), (parts[3].lower(), parts[4].lower())
    )


def _unconnected_item_identity(exclusion: PcbDrcExclusion) -> DrcExclusionItemIdentity | None:
    parts = exclusion.marker.split("|")
    if (
        len(parts) != 7
        or parts[0] != "unconnected_items"
        or not all(_INTEGER.fullmatch(value) for value in parts[1:3])
        or not parts[3]
        or not _INTEGER.fullmatch(parts[4])
        or not all(_UUID.fullmatch(value) for value in parts[5:7])
    ):
        return None
    return DrcExclusionItemIdentity(
        parts[0], int(parts[1]), int(parts[2]), (parts[5].lower(), parts[6].lower())
    )


def supported_drc_exclusion_identity(exclusion: PcbDrcExclusion) -> DrcExclusionItemIdentity | None:
    """Decode the supported ordinary and unconnected marker forms."""
    return ordinary_drc_exclusion_identity(exclusion) or _unconnected_item_identity(exclusion)


def possible_drc_exclusion_findings(
    exclusion: PcbDrcExclusion, findings: tuple[NativeDrcFinding, ...]
) -> tuple[NativeDrcFinding, ...]:
    """Find excluded native rows sharing rule and item IDs; marker position remains unverified."""
    identity = supported_drc_exclusion_identity(exclusion)
    if identity is None:
        return ()
    expected = sorted(identity.item_uuids)
    matches: list[NativeDrcFinding] = []
    for finding in findings:
        if not finding.excluded or finding.rule != identity.rule or len(finding.items) != 2:
            continue
        ids = tuple(item.uuid for item in finding.items)
        if any(value is None or not _UUID.fullmatch(value) for value in ids):
            continue
        if sorted(value.lower() for value in ids if value is not None) == expected:
            matches.append(finding)
    return tuple(matches)
