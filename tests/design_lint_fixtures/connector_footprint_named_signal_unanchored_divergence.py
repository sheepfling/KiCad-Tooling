"""Synthetic footprint-alias cases for unanchored named signal divergence."""

from __future__ import annotations

from kicad_tooling.hwrepo.netlist_contract_models import NetlistContract
from tests.connector_footprint_peer_support import peer_netlist


def unanchored_named_signal_divergence_netlist() -> NetlistContract:
    """Model distinct TX/RX nets on two fully comparable connector aliases."""
    return peer_netlist(
        assignments=(
            ("CHANNEL_ALPHA_LEFT", "CHANNEL_ALPHA_RIGHT"),
            ("CHANNEL_BETA_LEFT", "CHANNEL_BETA_RIGHT"),
        ),
        functions=("CHANNEL_ALPHA", "CHANNEL_BETA"),
        electrical_types=("output", "input"),
    )
