"""Require explicit peer requirements for every mapped power contact."""

import pytest
from pydantic import ValidationError

from kicad_tooling.hwrepo.connector_coverage import evaluate, source_matched_connector_pin_evidence
from kicad_tooling.hwrepo.models import ComponentContract, ConnectorInterfaceReview
from tests.design_lint_fixtures.connector_coverage import uart_header_interface, uart_peer_netlist

pytestmark = [pytest.mark.design_lint, pytest.mark.connector_lint, pytest.mark.power_lint]


@pytest.mark.parametrize("named", (False, True))
@pytest.mark.parametrize("enforce", (False, True))
def test_named_power_role_scope(named: bool, enforce: bool) -> None:
    base = uart_peer_netlist()
    interface = uart_header_interface("uart")
    interface = interface.model_copy(
        update={
            "pins": (interface.pins[0].model_copy(update={"role": "supply"}), *interface.pins[1:])
        }
    )
    observed = base.model_copy(
        update={
            "components": {"U1": ComponentContract(value="Synthetic", footprint="Synthetic:IC")},
            "component_pin_numbers": {**base.component_pin_numbers, "U1": ("1", "2")},
            "nets": {**base.nets, "UART1_TX": ("J1.1", "U1.1"), "GND": ("J1.3", "J2.3", "U1.2")},
        }
    )
    review = ConnectorInterfaceReview(
        reference="J1",
        disposition="interface",
        basis="Synthetic peer scope",
        interface_id="uart",
        pin_map={"1": "1", "2": "2", "3": "3"},
        require_external_power_peer=True,
        require_named_power_peer_roles=enforce,
        required_power_peer_pins={"3": ("U1.2",), **({"1": ("U1.1",)} if named else {})},
    )
    report = evaluate(
        observed, ("uart",), (review,), {"uart": interface}, interface_catalog_sha256="a" * 64
    )
    entry = next(item for item in report.entries if item.reference == "J1")
    assert (entry.status == "COVERED") == (named or not enforce)
    assert ("J1.1" in source_matched_connector_pin_evidence(observed, report)) == (
        named or not enforce
    )
    if enforce and not named:
        assert any("requires a named power peer" in issue for issue in entry.issues)


def test_named_power_scope_requires_named_policy() -> None:
    with pytest.raises(ValidationError):
        ConnectorInterfaceReview(
            reference="J1",
            disposition="interface",
            basis="Synthetic",
            interface_id="uart",
            pin_map={"3": "3"},
            require_external_power_peer=True,
            require_named_power_peer_roles=True,
        )
