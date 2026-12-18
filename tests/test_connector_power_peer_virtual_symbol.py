"""Native power symbols cannot serve as fitted board-side power peers."""

import pytest

from kicad_tooling.hwrepo.connector_coverage import evaluate
from kicad_tooling.hwrepo.models import ComponentContract, ConnectorInterfaceReview
from tests.design_lint_fixtures.connector_coverage import uart_header_interface, uart_peer_netlist

pytestmark = [pytest.mark.design_lint, pytest.mark.connector_lint, pytest.mark.power_lint]


@pytest.mark.parametrize("symbol", ("power:VCC", "Synthetic:Load"))
def test_power_symbol_cannot_satisfy_peer(symbol: str) -> None:
    base = uart_peer_netlist()
    observed = base.model_copy(
        update={
            "components": {"U1": ComponentContract(value="Synthetic", footprint="Synthetic:IC")},
            "component_symbols": {**base.component_symbols, "U1": symbol},
            "component_pin_numbers": {**base.component_pin_numbers, "U1": ("1",)},
            "nets": {**base.nets, "GND": ("J1.3", "J2.3", "U1.1")},
        }
    )
    review = ConnectorInterfaceReview(
        reference="J1",
        disposition="interface",
        basis="Synthetic board endpoint",
        interface_id="uart",
        pin_map={"1": "1", "2": "2", "3": "3"},
        require_external_power_peer=True,
        required_power_peer_pins={"3": ("U1.1",)},
    )
    report = evaluate(observed, ("uart",), (review,), {"uart": uart_header_interface("uart")})
    entry = next(item for item in report.entries if item.reference == "J1")
    assert (entry.status == "COVERED") == (symbol == "Synthetic:Load")
