"""Each common-domain participant needs a matching domain on another connector."""

import pytest

from kicad_tooling.hwrepo.connector_coverage import evaluate
from kicad_tooling.hwrepo.models import ComponentContract, ConnectorInterfaceReview, InterfaceRecord
from tests.design_lint_fixtures.connector_coverage import uart_header_interface, uart_peer_netlist

pytestmark = [pytest.mark.design_lint, pytest.mark.connector_lint, pytest.mark.power_lint]


@pytest.mark.parametrize("shared", (False, True))
def test_each_group_member_shares_a_domain(shared: bool) -> None:
    base = uart_peer_netlist()
    component = ComponentContract(value="Synthetic", footprint="Synthetic:Port")
    observed = base.model_copy(
        update={
            "components": {"J3": component},
            "component_symbols": {**base.component_symbols, "J3": "Connector_Generic:Conn_01x03"},
            "component_pin_numbers": {**base.component_pin_numbers, "J3": ("1", "2", "3")},
            "nets": {
                **base.nets,
                "J3_TX": ("J3.1",),
                "J3_RX": ("J3.2",),
                "GND": ("J1.3", "J2.3", "J3.3"),
            },
        }
    )
    interfaces: dict[str, InterfaceRecord] = {}
    reviews: list[ConnectorInterfaceReview] = []
    for ref in ("J1", "J2", "J3"):
        interface = uart_header_interface(ref)
        if ref == "J3" and not shared:
            interface = interface.model_copy(
                update={
                    "pins": (
                        *interface.pins[:2],
                        interface.pins[2].model_copy(update={"voltage_domain": "isolated"}),
                    )
                }
            )
        interfaces[ref] = interface
        reviews.append(
            ConnectorInterfaceReview(
                reference=ref,
                disposition="interface",
                basis="Synthetic shared scope",
                interface_id=ref,
                pin_map={"1": "1", "2": "2", "3": "3"},
                require_group_common_power_domains=True,
                power_domain_comparison_group="group",
                power_domain_comparison_basis="Synthetic",
                power_domain_group_members=("J1", "J2", "J3"),
            )
        )
    report = evaluate(observed, tuple(interfaces), tuple(reviews), interfaces)
    assert (report.status != "INCOMPLETE") == shared
    if not shared:
        entry = next(e for e in report.entries if e.reference == "J3")
        assert any("requires a shared role and domain" in issue for issue in entry.issues)
