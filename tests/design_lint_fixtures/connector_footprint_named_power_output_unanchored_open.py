"""Synthetic peer cases for unanchored named power-output opens."""

from __future__ import annotations

from kicad_tooling.hwrepo.netlist_contract_models import NetlistContract
from tests.connector_footprint_peer_support import peer_netlist


def unanchored_named_power_output_open_netlist(
    *,
    assignments: tuple[tuple[str | None, str | None], ...] = (
        ("BIAS_RAIL", None),
        ("PORT_ALPHA", "PORT_BETA"),
    ),
    pin_function: str = "BIAS_OUT",
    electrical_type: str = "power_out",
    dnp: tuple[str, ...] = (),
    part_id: str | None = None,
    incomplete_inventory: bool = False,
    missing_metadata_pin: str | None = None,
    ambiguous_pin: str | None = None,
) -> NetlistContract:
    """Build matching connector aliases with no common assignment anchor."""
    return peer_netlist(
        assignments=assignments,
        functions=(pin_function, "CHANNEL_IO"),
        electrical_types=(electrical_type, "bidirectional"),
        dnp=dnp,
        part_id=part_id,
        incomplete_inventory=incomplete_inventory,
        missing_metadata_pin=missing_metadata_pin,
        ambiguous_pin=ambiguous_pin,
    )
