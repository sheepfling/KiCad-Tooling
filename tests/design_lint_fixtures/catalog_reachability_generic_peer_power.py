"""Synthetic generic power-peer cases for active-rule reachability."""

from __future__ import annotations

from kicad_tooling.hwrepo.models import NetlistContract
from tests.design_lint_fixtures.connector_peer_pin_all_open import (
    generic_open_part_id_peer_netlist,
    generic_partial_open_part_id_peer_netlist,
)


def generic_peer_power_netlists() -> tuple[NetlistContract, ...]:
    """Reach generic peer power input/output open and partial-open rules."""
    return (
        generic_open_part_id_peer_netlist(target_pin_type="power_in"),
        generic_open_part_id_peer_netlist(target_pin_type="power_in", anchor_nets=()),
        generic_partial_open_part_id_peer_netlist(target_pin_type="power_in"),
        generic_partial_open_part_id_peer_netlist(
            target_pin_type="power_in",
            anchor_nets=(),
        ),
        generic_open_part_id_peer_netlist(target_pin_type="power_out"),
        generic_open_part_id_peer_netlist(
            target_pin_type="power_out",
            anchor_nets=tuple(f"PORT_{reference}" for reference in ("J1", "J2", "J3", "J4")),
        ),
        generic_partial_open_part_id_peer_netlist(target_pin_type="power_out"),
        generic_partial_open_part_id_peer_netlist(
            target_pin_type="power_out",
            anchor_nets=(),
        ),
    )
