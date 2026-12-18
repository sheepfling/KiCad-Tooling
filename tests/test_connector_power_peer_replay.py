"""Replayed connector coverage must retain current board-side peer evidence."""

import pytest

from kicad_tooling.hwrepo.connector_coverage import evaluate, source_matched_connector_pin_evidence
from kicad_tooling.hwrepo.models import ComponentContract, ConnectorInterfaceReview
from tests.design_lint_fixtures.connector_coverage import (
    inventory_review,
    uart_header_interface,
    uart_peer_netlist,
)

pytestmark = [pytest.mark.design_lint, pytest.mark.connector_lint, pytest.mark.power_lint]


@pytest.mark.parametrize("change", ("none", "removed", "moved", "dnp", "inventory"))
def test_power_peer_replay_requires_current_native_evidence(change: str) -> None:
    base = uart_peer_netlist()
    observed = base.model_copy(
        update={
            "nets": {**base.nets, "GND": ("J1.3", "J2.3", "U1.1")},
            "components": {"U1": ComponentContract(value="Synthetic", footprint="Synthetic:IC")},
            "component_pin_numbers": {**base.component_pin_numbers, "U1": ("1",)},
        }
    )
    reviews = (
        ConnectorInterfaceReview(
            reference="J1",
            disposition="interface",
            basis="Synthetic reviewed return",
            interface_id="uart",
            pin_map={"1": "1", "2": "2", "3": "3"},
            require_external_power_peer=True,
            required_power_peer_pins={"3": ("U1.1",)},
        ),
        ConnectorInterfaceReview(
            reference="J2", disposition="not_applicable", basis="Synthetic exclusion"
        ),
    )
    report = evaluate(
        observed,
        ("uart",),
        reviews,
        {"uart": uart_header_interface("uart")},
        interface_catalog_sha256="a" * 64,
        inventory_review=inventory_review(),
    )
    assert report.status == "COMPLETE"
    assert report.entries[0].required_power_peer_pins == {"3": ("U1.1",)}
    update: dict[str, object] = {}
    if change in {"removed", "moved"}:
        update["nets"] = {**base.nets, **({"OTHER": ("U1.1",)} if change == "moved" else {})}
    if change == "dnp":
        update["dnp_components"] = ("U1",)
    if change == "inventory":
        update["component_pin_numbers"] = base.component_pin_numbers
    current = observed.model_copy(update=update)
    assert bool(source_matched_connector_pin_evidence(current, report)) == (change == "none")
