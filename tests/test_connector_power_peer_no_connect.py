"""A native no-connect pin cannot prove a fitted connector power peer."""

import pytest

from kicad_tooling.hwrepo.connector_coverage import evaluate, source_matched_connector_pin_evidence
from kicad_tooling.hwrepo.models import ComponentContract, ConnectorInterfaceReview
from tests.design_lint_fixtures.connector_coverage import (
    uart_header_interface,
    uart_peer_netlist,
)

pytestmark = [pytest.mark.design_lint, pytest.mark.connector_lint, pytest.mark.power_lint]


@pytest.mark.parametrize("peer_policy", ("any", "component", "pin"))
@pytest.mark.parametrize("no_connect", (False, True))
def test_no_connect_peer_cannot_satisfy_power_requirement(
    peer_policy: str, no_connect: bool
) -> None:
    base = uart_peer_netlist()
    observed = base.model_copy(
        update={
            "nets": {**base.nets, "GND": ("J1.3", "J2.3", "U1.1")},
            "components": {"U1": ComponentContract(value="Synthetic", footprint="Synthetic:IC")},
            "component_pin_numbers": {**base.component_pin_numbers, "U1": ("1",)},
            "pin_electrical_types": {"U1.1": "no_connect" if no_connect else "passive"},
        }
    )
    review = ConnectorInterfaceReview(
        reference="J1",
        disposition="interface",
        basis="Synthetic power peer",
        interface_id="uart",
        pin_map={"1": "1", "2": "2", "3": "3"},
        require_external_power_peer=True,
        required_power_peer_components={"3": ("U1",)} if peer_policy == "component" else {},
        required_power_peer_pins={"3": ("U1.1",)} if peer_policy == "pin" else {},
    )
    report = evaluate(
        observed,
        ("uart",),
        (review,),
        {"uart": uart_header_interface("uart")},
        interface_catalog_sha256="a" * 64,
    )
    entry = next(item for item in report.entries if item.reference == "J1")
    assert (entry.status == "COVERED") == (not no_connect)
    assert ("J1.3" in source_matched_connector_pin_evidence(observed, report)) == (not no_connect)
