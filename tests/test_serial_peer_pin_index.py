"""Named, single-source indexes for serial-peer review scans."""

from __future__ import annotations

from unittest.mock import patch

import pytest

from kicad_tooling.hwrepo.netlist_pin_assignments import netlist_pin_net_index
from kicad_tooling.hwrepo.serial_peer_reference_domains import pin_index
from kicad_tooling.hwrepo.serial_peer_reference_scan import scan_serial_peer_reference_reviews
from kicad_tooling.hwrepo.serial_peer_reference_types import SerialPeerPinIndex
from tests.serial_peer_reference_support import serial_reference_netlist

pytestmark = [pytest.mark.design_lint, pytest.mark.interface_lint, pytest.mark.architecture]


def test_pin_index_keeps_all_native_indexes_in_one_named_record() -> None:
    observed = serial_reference_netlist(dnp=("U2",))

    index = pin_index(observed)

    assert isinstance(index, SerialPeerPinIndex)
    assert index.pin_nets["u1.1"] == frozenset({"UART_A"})
    assert index.references == {"u1": "U1", "u2": "U2"}
    assert index.symbols["u1"] == "Synthetic:UartTransmitter"
    assert index.footprints["u1"] == "Package:UART-TX"
    assert index.pin_numbers["u1"] == ("1", "2", "8", "9")
    assert index.dnp_references == frozenset({"u2"})
    assert index.functions_by_pin_key["u1.1"] == "UART1_TX"
    assert index.electrical_types_by_pin_key["u1.1"] == "output"
    with pytest.raises(TypeError):
        index.references["u1"] = "U99"  # type: ignore[index]
    with pytest.raises(TypeError):
        index.functions_by_pin_key["u1.1"] = "UART1_RX"  # type: ignore[index]


def test_serial_reference_scan_reuses_pin_assignments_for_native_links() -> None:
    observed = serial_reference_netlist()

    with (
        patch(
            "kicad_tooling.hwrepo.serial_peer_reference_domains.netlist_pin_net_index",
            wraps=netlist_pin_net_index,
        ) as index_factory,
        patch(
            "kicad_tooling.hwrepo.serial_participants.netlist_pin_net_index",
            wraps=netlist_pin_net_index,
        ) as participant_factory,
    ):
        scan_serial_peer_reference_reviews(observed)

    index_factory.assert_called_once_with(observed)
    participant_factory.assert_not_called()
