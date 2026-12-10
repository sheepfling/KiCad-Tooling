"""Source-identity regressions for RS-485 one-sided-open pin evidence."""

from __future__ import annotations

from dataclasses import replace

import pytest

from kicad_tooling.hwrepo.design_lint_rs485_unconnected_candidate_evidence import (
    Rs485UnconnectedDataPinEvidence,
    Rs485UnconnectedLinePinEvidence,
)
from kicad_tooling.hwrepo.netlist_contract_models import NetlistContract
from kicad_tooling.hwrepo.rs485_unconnected_pin_inventory import (
    Rs485TransceiverPinInventory,
    rs485_transceiver_pin_inventories,
)
from tests.design_lint_fixtures.rs485_unconnected_data_pins import (
    rs485_unconnected_data_netlist,
)
from tests.design_lint_fixtures.rs485_unconnected_line_pin import (
    rs485_unconnected_line_netlist,
)

pytestmark = [pytest.mark.design_lint, pytest.mark.interface_lint, pytest.mark.evidence_lint]


@pytest.mark.design_lint_rule(rule_id="bus.rs485_unconnected_data_pin")
def test_data_pair_projection_keeps_the_existing_source_evidence() -> None:
    source = rs485_unconnected_data_netlist()
    (inventory,) = rs485_transceiver_pin_inventories(source)
    pair = inventory.one_sided_open_pair(*inventory.pin_functions)

    assert pair is not None
    assert (pair.open_pin.pin, pair.paired_pin.pin, pair.paired_net) == (
        "U1.2",
        "U1.1",
        "HOST_TX",
    )
    evidence = Rs485UnconnectedDataPinEvidence.from_pair(pair)
    assert evidence.projection().evidence == {
        "U1.2": (),
        "function": ("R",),
        "rs485_data_role": ("receiver-output",),
        "paired_pin": ("U1.1",),
        "paired_function": ("D",),
        "paired_role": ("driver-input",),
        "paired_net": ("HOST_TX",),
        "identity_basis": ("Synthetic:Rs485Transceiver RS-485 transceiver",),
    }


@pytest.mark.design_lint_rule(rule_id="bus.rs485_unconnected_line_pin")
def test_line_pair_projection_keeps_the_existing_native_inventory() -> None:
    source = rs485_unconnected_line_netlist()
    (inventory,) = rs485_transceiver_pin_inventories(source)
    pair = inventory.one_sided_open_pair(*inventory.pin_functions)

    assert pair is not None
    assert (pair.open_pin.pin, pair.paired_pin.pin, pair.paired_net) == (
        "U1.1",
        "U1.2",
        "RS485_B",
    )
    evidence = Rs485UnconnectedLinePinEvidence.from_pair(pair)
    assert evidence.projection().evidence == {
        "component": ("U1",),
        "open_pin": ("U1.1",),
        "open_function": ("A",),
        "open_role": ("a",),
        "paired_pin": ("U1.2",),
        "paired_function": ("B",),
        "paired_net": ("RS485_B",),
        "identity_basis": ("Synthetic:Rs485Transceiver RS-485 transceiver",),
        "component_pin_inventory": ("1", "2"),
    }


def test_inventory_rejects_stale_identity_or_pin_assignments() -> None:
    source = rs485_unconnected_data_netlist()
    (inventory,) = rs485_transceiver_pin_inventories(source)

    with pytest.raises(ValueError, match="identity basis"):
        replace(inventory, identity_basis="stale source identity")
    with pytest.raises(ValueError, match="assignments"):
        replace(inventory, net_assignments={})


@pytest.mark.parametrize(
    "source",
    (
        pytest.param(rs485_unconnected_data_netlist(open_pin=None), id="data-connected"),
        pytest.param(rs485_unconnected_line_netlist(open_role=None), id="line-connected"),
    ),
)
def test_complete_pairs_do_not_create_one_sided_open_evidence(source: NetlistContract) -> None:
    (inventory,) = rs485_transceiver_pin_inventories(source)

    assert inventory.one_sided_open_pair(*inventory.pin_functions) is None


def test_inventory_return_type_is_the_declared_source_owner() -> None:
    (inventory,) = rs485_transceiver_pin_inventories(rs485_unconnected_data_netlist())

    assert isinstance(inventory, Rs485TransceiverPinInventory)
    assert inventory.reference == "U1"
    assert inventory.pin_numbers == ("1", "2")
