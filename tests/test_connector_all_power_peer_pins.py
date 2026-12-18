"""All reviewed external power pins must be connected when requested."""

import pytest
from pydantic import ValidationError

from kicad_tooling.hwrepo.connector_coverage import evaluate
from kicad_tooling.hwrepo.models import ComponentContract, ConnectorInterfaceReview
from tests.design_lint_fixtures.connector_coverage import uart_header_interface, uart_peer_netlist

pytestmark = [pytest.mark.design_lint, pytest.mark.connector_lint, pytest.mark.power_lint]


@pytest.mark.parametrize("both", (False, True))
@pytest.mark.parametrize("all_required", (False, True))
def test_all_named_power_pins_are_optional_policy(both: bool, all_required: bool) -> None:
    base = uart_peer_netlist()
    observed = base.model_copy(
        update={
            "nets": {
                **base.nets,
                "GND": ("J1.3", "J2.3", "U1.1", *(("U1.2",) if both else ())),
            },
            "components": {"U1": ComponentContract(value="Synthetic", footprint="Synthetic:IC")},
            "component_pin_numbers": {**base.component_pin_numbers, "U1": ("1", "2")},
        }
    )
    review = ConnectorInterfaceReview(
        reference="J1",
        disposition="interface",
        basis="Synthetic reviewed power pins",
        interface_id="uart",
        pin_map={"1": "1", "2": "2", "3": "3"},
        require_external_power_peer=True,
        required_power_peer_pins={"3": ("U1.1", "U1.2")},
        require_all_power_peer_pins=all_required,
    )
    report = evaluate(observed, ("uart",), (review,), {"uart": uart_header_interface("uart")})
    entry = next(item for item in report.entries if item.reference == "J1")
    assert (entry.status == "COVERED") == (both or not all_required)
    if all_required and not both:
        assert any("u1.2" in issue for issue in entry.issues)


def test_all_pin_policy_requires_exact_pins() -> None:
    with pytest.raises(ValidationError):
        ConnectorInterfaceReview(
            reference="J1",
            disposition="interface",
            basis="Synthetic review",
            interface_id="uart",
            pin_map={"1": "1"},
            require_all_power_peer_pins=True,
        )
