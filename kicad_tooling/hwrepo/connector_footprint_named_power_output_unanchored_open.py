"""Review named power-output opens across unanchored connector aliases."""

from __future__ import annotations

from typing import Literal

from .connector_coverage_models import ConnectorCoverageReport
from .connector_footprint_open_named_candidates import open_named_outlier_candidates
from .connector_footprint_peer_pin_types import ConnectorFootprintPeerPinScan
from .connector_identity import (
    is_named_supply_function,
    is_return_function,
    pin_function_is_generic,
)
from .design_lint_types import Candidate

RULE_ID: Literal["connector.footprint_named_power_output_open_outlier_unanchored"] = (
    "connector.footprint_named_power_output_open_outlier_unanchored"
)


def unanchored_named_power_output_open_candidates(
    scan: ConnectorFootprintPeerPinScan,
    coverage: ConnectorCoverageReport | None = None,
) -> tuple[Candidate, ...]:
    """Prompt on explicit power outputs open across peers with no shared-net anchor."""
    records = tuple(
        item
        for item in scan.unanchored_open_outliers
        if item.pin_electrical_type.strip().casefold() == "power_out"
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
