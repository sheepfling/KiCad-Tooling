"""Project-classified custom connectors cannot serve as board-side power peers."""

import pytest

from kicad_tooling.hwrepo.connector_coverage import evaluate, source_matched_connector_pin_evidence
from kicad_tooling.hwrepo.models import ComponentContract, ConnectorInterfaceReview
from tests.design_lint_fixtures.connector_coverage import uart_header_interface, uart_peer_netlist

pytestmark = [pytest.mark.design_lint, pytest.mark.connector_lint, pytest.mark.power_lint]


@pytest.mark.parametrize("board_peer", (False, True))
def test_reviewed_custom_connector_is_not_a_board_endpoint(board_peer: bool) -> None:
    base = uart_peer_netlist()
    observed = base.model_copy(
        update={
            "components": {
                "PORTA": ComponentContract(value="Synthetic", footprint="Synthetic:Port"),
                "U1": ComponentContract(value="Synthetic", footprint="Synthetic:IC"),
            },
            "component_symbols": {
                "J1": base.component_symbols["J1"],
                "PORTA": "Custom:Port",
            },
            "component_pin_numbers": {"J1": ("1", "2", "3"), "PORTA": ("3",), "U1": ("1",)},
            "pin_functions": {**base.pin_functions},
            "nets": {
                "UART1_TX": ("J1.1",),
                "UART1_RX": ("J1.2",),
                "GND": ("J1.3", "PORTA.3", *(("U1.1",) if board_peer else ())),
            },
        }
    )
    reviews = (
        ConnectorInterfaceReview(
            reference="J1",
            disposition="interface",
            basis="Synthetic board-side power",
            interface_id="uart",
            pin_map={"1": "1", "2": "2", "3": "3"},
            require_external_power_peer=True,
            required_power_peer_pins={"3": ("PORTA.3", "U1.1")},
        ),
        ConnectorInterfaceReview(
            reference="PORTA", disposition="not_applicable", basis="Synthetic custom connector"
        ),
    )
    report = evaluate(
        observed,
        ("uart",),
        reviews,
        {"uart": uart_header_interface("uart")},
        interface_catalog_sha256="a" * 64,
    )
    entry = next(item for item in report.entries if item.reference == "J1")
    assert (entry.status == "COVERED") == board_peer
    assert ("J1.3" in source_matched_connector_pin_evidence(observed, report)) == board_peer
