"""Shared rule identifiers for named connector open-outlier behavior."""

from __future__ import annotations

from typing import Literal

ConnectorNamedOpenRuleId = Literal[
    "connector.footprint_named_power_input_open_outlier",
    "connector.footprint_named_power_output_open_outlier",
    "connector.footprint_named_signal_input_open_outlier",
    "connector.footprint_named_signal_output_open_outlier",
    "connector.footprint_named_passive_open_outlier",
    "connector.footprint_named_signal_mode_dependent_open_outlier",
    "connector.footprint_passive_supply_open_outlier",
]
