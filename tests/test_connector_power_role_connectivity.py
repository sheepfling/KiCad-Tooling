"""Opt-in coverage for connector power and return contacts left open."""

import pytest

from kicad_tooling.hwrepo.connector_coverage import evaluate
from kicad_tooling.hwrepo.models import ConnectorInterfaceReview
from tests.design_lint_fixtures.connector_coverage import (
    inventory_review,
    uart_header_interface,
    uart_peer_netlist,
)

pytestmark = [pytest.mark.design_lint, pytest.mark.connector_lint, pytest.mark.return_path_lint]


@pytest.mark.parametrize("strict", (False, True))
@pytest.mark.parametrize("connected", (False, True))
def test_mapped_return_requires_assignment_when_requested(strict, connected):
    interface = uart_header_interface("uart")
    observed = uart_peer_netlist(split_return=False)
    if not connected:
        observed = observed.model_copy(update={"nets": {**observed.nets, "GND": ("J2.3",)}})
    review = ConnectorInterfaceReview(
        reference="J1",
        disposition="interface",
        basis="Synthetic connector pinout",
        interface_id="uart",
        pin_map={"1": "1", "2": "2", "3": "3"},
        require_connected_power_roles=strict,
    )
    other = ConnectorInterfaceReview(
        reference="J2", disposition="not_applicable", basis="Outside this synthetic scope"
    )
    report = evaluate(
        observed,
        ("uart",),
        (review, other),
        {"uart": interface},
        inventory_review=inventory_review(),
    )
    entry = next(item for item in report.entries if item.reference == "J1")
    assert (entry.status == "INCOMPLETE") == (strict and not connected)
    if strict and not connected:
        assert any("J1.3 mapped return" in issue for issue in entry.issues)


def test_mapped_supply_is_checked_without_requiring_signal_assignment():
    interface = uart_header_interface("uart")
    interface = interface.model_copy(
        update={
            "pins": (
                interface.pins[0].model_copy(update={"role": "supply"}),
                *interface.pins[1:],
            )
        }
    )
    observed = uart_peer_netlist().model_copy(update={"nets": {"GND": ("J1.3", "J2.3")}})
    review = ConnectorInterfaceReview(
        reference="J1",
        disposition="interface",
        basis="Synthetic connector pinout",
        interface_id="uart",
        pin_map={"1": "1", "2": "2", "3": "3"},
        require_connected_power_roles=True,
    )
    report = evaluate(observed, ("uart",), (review,), {"uart": interface})
    entry = next(item for item in report.entries if item.reference == "J1")
    assert entry.status == "INCOMPLETE"
    assert any("J1.1 mapped supply" in issue for issue in entry.issues)
    assert not any("J1.2" in issue for issue in entry.issues)
