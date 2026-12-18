"""Conflicting native identities cannot prove a board-side power peer."""

import pytest

from kicad_tooling.hwrepo.connector_coverage import evaluate
from kicad_tooling.hwrepo.models import ComponentContract, ConnectorInterfaceReview
from tests.design_lint_fixtures.connector_coverage import uart_header_interface, uart_peer_netlist

pytestmark = [pytest.mark.design_lint, pytest.mark.connector_lint, pytest.mark.power_lint]


@pytest.mark.parametrize("case", ("valid", "symbol-case", "symbol-duplicate", "inventory-case"))
def test_conflicting_power_peer_identity(case: str) -> None:
    base = uart_peer_netlist()
    symbols = {**base.component_symbols, "U1": "Synthetic:Load"}
    inventory = {**base.component_pin_numbers, "U1": ("1",)}
    if case == "symbol-case":
        symbols["u1"] = symbols.pop("U1")
    elif case == "symbol-duplicate":
        symbols["u1"] = "Synthetic:Other"
    elif case == "inventory-case":
        inventory["u1"] = inventory.pop("U1")
    observed = base.model_copy(
        update={
            "components": {"U1": ComponentContract(value="Synthetic", footprint="Synthetic:IC")},
            "component_symbols": symbols,
            "component_pin_numbers": inventory,
            "nets": {**base.nets, "GND": ("J1.3", "J2.3", "U1.1")},
        }
    )
    review = ConnectorInterfaceReview(
        reference="J1",
        disposition="interface",
        basis="Synthetic peer identity",
        interface_id="uart",
        pin_map={"1": "1", "2": "2", "3": "3"},
        require_external_power_peer=True,
        required_power_peer_pins={"3": ("U1.1",)},
    )
    report = evaluate(observed, ("uart",), (review,), {"uart": uart_header_interface("uart")})
    entry = next(item for item in report.entries if item.reference == "J1")
    assert (entry.status == "COVERED") == (case == "valid")
