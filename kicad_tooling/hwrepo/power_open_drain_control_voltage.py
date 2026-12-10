"""Compatibility import for the open-drain control voltage rule."""

from .power_open_drain_voltage import CONTROL_RULE_ID as RULE_ID
from .power_open_drain_voltage import open_drain_control_pullup_voltage_candidates

__all__ = ("RULE_ID", "open_drain_control_pullup_voltage_candidates")
