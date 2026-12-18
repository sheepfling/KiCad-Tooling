"""Reviewed board-side power peers must be present on the contact's net."""

import pytest
from pydantic import ValidationError

from kicad_tooling.hwrepo.connector_coverage import evaluate
from kicad_tooling.hwrepo.models import ComponentContract, ConnectorInterfaceReview
from tests.design_lint_fixtures.connector_coverage import uart_header_interface, uart_peer_netlist

pytestmark = [pytest.mark.design_lint, pytest.mark.connector_lint, pytest.mark.power_lint]


@pytest.mark.parametrize(
    "case,complete",
    (("correct", True), ("other-connector", False), ("wrong-net", False), ("dnp", False)),
)
def test_named_power_peer_requires_a_fitted_component_on_the_same_net(
    case: str, complete: bool
) -> None:
    observed = uart_peer_netlist()
    nets = {**observed.nets, "GND": ("J1.3", "J2.3")}
    if case == "wrong-net":
        nets["OTHER"] = ("U1.1",)
    elif case != "other-connector":
        nets["GND"] += ("U1.1",)
    observed = observed.model_copy(
        update={
            "nets": nets,
            "components": {"U1": ComponentContract(value="Synthetic", footprint="Synthetic:IC")},
            "component_pin_numbers": {**observed.component_pin_numbers, "U1": ("1",)},
            "dnp_components": ("U1",) if case == "dnp" else (),
        }
    )
    review = ConnectorInterfaceReview(
        reference="J1",
        disposition="interface",
        basis="Synthetic reviewed board-side return",
        interface_id="uart",
        pin_map={"1": "1", "2": "2", "3": "3"},
        require_external_power_peer=True,
        required_power_peer_components={"3": ("U1",)},
    )
    report = evaluate(observed, ("uart",), (review,), {"uart": uart_header_interface("uart")})
    entry = next(item for item in report.entries if item.reference == "J1")
    assert (entry.status == "COVERED") == complete
    if not complete:
        assert any("reviewed set u1" in issue for issue in entry.issues)


@pytest.mark.parametrize(
    "peers,enabled",
    (
        ({"4": ("U1",)}, True),
        ({"3": ("J1",)}, True),
        ({"3": ()}, True),
        ({"3": ("U1", "u1")}, True),
        ({"3": ("U1",)}, False),
    ),
)
def test_invalid_named_power_peer_policy_is_rejected(
    peers: dict[str, tuple[str, ...]], enabled: bool
) -> None:
    with pytest.raises(ValidationError):
        ConnectorInterfaceReview(
            reference="J1",
            disposition="interface",
            basis="Synthetic pinout",
            interface_id="uart",
            pin_map={"1": "1", "2": "2", "3": "3"},
            require_external_power_peer=enabled,
            required_power_peer_components=peers,
        )


def test_named_power_peer_must_be_a_power_role() -> None:
    review = ConnectorInterfaceReview(
        reference="J1",
        disposition="interface",
        basis="Synthetic pinout",
        interface_id="uart",
        pin_map={"1": "1", "2": "2", "3": "3"},
        require_external_power_peer=True,
        required_power_peer_components={"1": ("U1",)},
    )
    report = evaluate(
        uart_peer_netlist(), ("uart",), (review,), {"uart": uart_header_interface("uart")}
    )
    entry = next(item for item in report.entries if item.reference == "J1")
    assert entry.status == "INCOMPLETE"
    assert any("requires a mapped supply or return role" in issue for issue in entry.issues)
