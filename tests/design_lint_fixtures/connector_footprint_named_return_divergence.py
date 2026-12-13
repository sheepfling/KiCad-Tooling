"""Synthetic connector-alias cases for named return assignment divergence."""

from __future__ import annotations

from kicad_tooling.hwrepo.netlist_contract_models import NetlistContract
from tests.connector_footprint_peer_support import peer_netlist


def named_return_divergence_netlist(
    *,
    assignments: tuple[tuple[str | None, str | None], ...] = (
        ("RETURN_DOMAIN_A", "RETURN_DOMAIN_B"),
        (None, None),
    ),
    pin_function: str = "GND",
    electrical_type: str = "passive",
    dnp: tuple[str, ...] = (),
    part_id: str | None = None,
    incomplete_inventory: bool = False,
    missing_metadata_pin: str | None = None,
    ambiguous_pin: str | None = None,
) -> NetlistContract:
    """Build two complete footprint peers with a role-controlled return pin."""
    return peer_netlist(
        assignments=assignments,
        functions=(pin_function, "Pin_2"),
        electrical_types=(electrical_type, "passive"),
        dnp=dnp,
        part_id=part_id,
        incomplete_inventory=incomplete_inventory,
        missing_metadata_pin=missing_metadata_pin,
        ambiguous_pin=ambiguous_pin,
    )
