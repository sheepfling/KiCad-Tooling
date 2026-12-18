"""Exact board-side pin alternatives for mapped connector power contacts."""

import pytest
from pydantic import ValidationError

from kicad_tooling.hwrepo.connector_coverage import evaluate
from kicad_tooling.hwrepo.models import ComponentContract, ConnectorInterfaceReview
from tests.design_lint_fixtures.connector_coverage import uart_header_interface, uart_peer_netlist

pytestmark = [pytest.mark.design_lint, pytest.mark.connector_lint, pytest.mark.power_lint]


@pytest.mark.parametrize(
    "case,complete",
    (
        ("correct", True),
        ("wrong-pin", False),
        ("open", False),
        ("ambiguous", False),
        ("dnp", False),
    ),
)
def test_exact_power_peer_requires_the_reviewed_fitted_pin(case: str, complete: bool) -> None:
    observed = uart_peer_netlist()
    nets = {**observed.nets, "GND": ("J1.3", "J2.3", "U1.2" if case == "wrong-pin" else "U1.1")}
    if case == "ambiguous":
        nets["OTHER"] = ("U1.1",)
    observed = observed.model_copy(
        update={
            "nets": nets,
            "components": {"U1": ComponentContract(value="Synthetic", footprint="Synthetic:IC")},
            "component_pin_numbers": {**observed.component_pin_numbers, "U1": ("1", "2")},
            "unconnected_nets": {"open": ("U1.1",)} if case == "open" else {},
            "dnp_components": ("U1",) if case == "dnp" else (),
        }
    )
    review = ConnectorInterfaceReview(
        reference="J1",
        disposition="interface",
        basis="Synthetic reviewed pin-to-pin return",
        interface_id="uart",
        pin_map={"1": "1", "2": "2", "3": "3"},
        require_external_power_peer=True,
        required_power_peer_pins={"3": ("U1.1", "U2.1")},
    )
    report = evaluate(observed, ("uart",), (review,), {"uart": uart_header_interface("uart")})
    entry = next(item for item in report.entries if item.reference == "J1")
    assert (entry.status == "COVERED") == complete
    if not complete:
        assert any("reviewed set u1.1, u2.1" in issue for issue in entry.issues)


@pytest.mark.parametrize("targets", ((), ("J1.3",), ("U1",), ("U1.1.2",), ("U1.1", "u1.1")))
def test_invalid_exact_power_peer_policy(targets: tuple[str, ...]) -> None:
    with pytest.raises(ValidationError):
        ConnectorInterfaceReview(
            reference="J1",
            disposition="interface",
            basis="Synthetic review",
            interface_id="uart",
            pin_map={"1": "1", "2": "2", "3": "3"},
            require_external_power_peer=True,
            required_power_peer_pins={"3": targets},
        )


def test_component_and_pin_policies_cannot_overlap() -> None:
    with pytest.raises(ValidationError):
        ConnectorInterfaceReview(
            reference="J1",
            disposition="interface",
            basis="Synthetic review",
            interface_id="uart",
            pin_map={"1": "1", "2": "2", "3": "3"},
            require_external_power_peer=True,
            required_power_peer_components={"3": ("U1",)},
            required_power_peer_pins={"3": ("U1.1",)},
        )
