"""Inventory-only connector candidates from standard footprint-library identity."""

from __future__ import annotations

from collections.abc import Mapping
from types import MappingProxyType

from .connector_coverage_models import ConnectorFootprintCandidateEvidence
from .netlist_contract_models import NetlistContract

_CONNECTOR_FOOTPRINT_LIBRARY = "connector"
_CONNECTOR_FOOTPRINT_PREFIX = "connector_"
_TERMINAL_BLOCK_FOOTPRINT_LIBRARY = "terminalblock"
_TERMINAL_BLOCK_FOOTPRINT_PREFIX = "terminalblock_"
_REVIEW_ONLY_CONTACT_FOOTPRINT_LIBRARIES = frozenset({"battery", "display", "jumper", "socket"})
_TEST_POINT_FOOTPRINT_PREFIXES = ("connector_testpoint", "terminalblock_testpoint")


def electrical_connector_footprint_library(library: str) -> bool:
    """Return whether a footprint family may feed connector electrical heuristics."""
    normalized_library = library.strip().casefold()
    return (
        normalized_library in {_CONNECTOR_FOOTPRINT_LIBRARY, _TERMINAL_BLOCK_FOOTPRINT_LIBRARY}
        or normalized_library.startswith(
            (_CONNECTOR_FOOTPRINT_PREFIX, _TERMINAL_BLOCK_FOOTPRINT_PREFIX)
        )
    ) and not normalized_library.startswith(_TEST_POINT_FOOTPRINT_PREFIXES)


def connector_footprint_inventory_candidates(
    observed: NetlistContract,
) -> Mapping[str, ConnectorFootprintCandidateEvidence]:
    """Return footprint clues for source-bound inventory coverage.

    A standard ``Connector``/``Connector_*`` or
    ``TerminalBlock``/``TerminalBlock_*`` footprint library is a coverage clue
    and may scope narrow connector electrical heuristics. Standard ``Battery``,
    ``Display``, ``Jumper``, and ``Socket`` footprint libraries add inventory
    review candidates only; the family name does not establish an external
    interface. The standard ``TestPoint`` library is outside these families,
    and connector/terminal-block test-point aliases are excluded because test
    pads do not represent external connector interfaces. The result does not
    identify a pinout or electrical requirement.
    """
    candidates: dict[str, ConnectorFootprintCandidateEvidence] = {}
    for reference, component in observed.components.items():
        library, separator, footprint = component.footprint.strip().partition(":")
        if not separator or not library.strip() or not footprint.strip():
            continue
        normalized_library = library.strip().casefold()
        if not (
            electrical_connector_footprint_library(normalized_library)
            or normalized_library in _REVIEW_ONLY_CONTACT_FOOTPRINT_LIBRARIES
        ):
            continue
        if normalized_library.startswith(_TEST_POINT_FOOTPRINT_PREFIXES):
            continue
        candidates[reference] = ConnectorFootprintCandidateEvidence(
            library=library.strip(),
            footprint=footprint.strip(),
        )
    return MappingProxyType(
        dict(sorted(candidates.items(), key=lambda item: (item[0].casefold(), item[0])))
    )
