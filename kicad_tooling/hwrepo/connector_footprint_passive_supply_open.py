"""Review a passive supply contact left open on one connector peer."""

from __future__ import annotations

from typing import Literal

from .connector_coverage_models import ConnectorCoverageReport
from .connector_footprint_open_named_candidates import open_named_outlier_candidates
from .connector_footprint_peer_pin_types import ConnectorFootprintPeerPinScan
from .connector_identity import is_named_supply_function
from .design_lint_types import Candidate

RULE_ID: Literal["connector.footprint_passive_supply_open_outlier"] = (
    "connector.footprint_passive_supply_open_outlier"
)


def footprint_passive_supply_open_outlier_candidates(
    scan: ConnectorFootprintPeerPinScan,
    coverage: ConnectorCoverageReport | None = None,
) -> tuple[Candidate, ...]:
    """Review a passive supply contact open on one metadata-matched connector peer."""
    records = tuple(
        item
        for item in scan.open_outliers
        if item.pin_electrical_type.strip().casefold() == "passive"
        and is_named_supply_function(item.pin_function)
        and item.common_anchor_pin_numbers
        and item.open_pins
        and all(len(nets) <= 1 for nets in item.assignments.values())
        and len({net for nets in item.assignments.values() for net in nets}) == 1
    )
    return open_named_outlier_candidates(
        scan,
        records,
        coverage=coverage,
        rule_id=RULE_ID,
    )
