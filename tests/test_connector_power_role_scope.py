"""Requested power checks require an explicit mapped power role."""

import pytest

from kicad_tooling.hwrepo.connector_coverage import evaluate
from kicad_tooling.hwrepo.models import ConnectorInterfaceReview
from tests.design_lint_fixtures.connector_coverage import uart_header_interface, uart_peer_netlist

pytestmark = [pytest.mark.design_lint, pytest.mark.connector_lint, pytest.mark.power_lint]


@pytest.mark.parametrize("check", ("none", "connected", "external"))
def test_power_policy_needs_a_classified_contact(check: str) -> None:
    interface = uart_header_interface("uart")
    interface = interface.model_copy(
        update={"pins": tuple(pin.model_copy(update={"role": "signal"}) for pin in interface.pins)}
    )
    review = ConnectorInterfaceReview(
        reference="J1",
        disposition="interface",
        basis="Synthetic signal-only interface",
        interface_id="uart",
        pin_map={"1": "1", "2": "2", "3": "3"},
        require_connected_power_roles=check == "connected",
        require_external_power_peer=check == "external",
    )
    report = evaluate(uart_peer_netlist(), ("uart",), (review,), {"uart": interface})
    entry = next(item for item in report.entries if item.reference == "J1")
    assert (entry.status == "COVERED") == (check == "none")
    if check != "none":
        assert any("at least one mapped supply or return role" in issue for issue in entry.issues)
