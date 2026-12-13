"""Review named signal opens across unanchored footprint-alias connectors."""

from __future__ import annotations

from .connector_coverage_models import ConnectorCoverageReport
from .connector_footprint_open_named_candidates import open_named_outlier_candidates
from .connector_footprint_peer_pin_types import (
    SIGNAL_ELECTRICAL_TYPES,
    ConnectorFootprintPeerPinScan,
)
from .connector_identity import (
    is_named_supply_function,
    is_return_function,
    pin_function_is_generic,
)
from .design_lint_types import Candidate

RULE_ID = "connector.footprint_named_signal_open_outlier_unanchored"


def unanchored_named_signal_open_candidates(
    scan: ConnectorFootprintPeerPinScan,
    coverage: ConnectorCoverageReport | None = None,
) -> tuple[Candidate, ...]:
    """Prompt when an explicit signal is assigned on some peers and open on another."""
    records = tuple(
        item
        for item in scan.unanchored_open_outliers
        if item.pin_electrical_type.strip().casefold() in SIGNAL_ELECTRICAL_TYPES
        and not pin_function_is_generic(item.pin_function)
        and not is_named_supply_function(item.pin_function)
        and not is_return_function(item.pin_function)
    )
    return open_named_outlier_candidates(
        scan,
        records,
        coverage=coverage,
        rule_id=RULE_ID,
    )
