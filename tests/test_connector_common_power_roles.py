"""Reviewed parallel power contacts can require one common schematic net."""

import pytest

from kicad_tooling.hwrepo.connector_coverage import evaluate
from kicad_tooling.hwrepo.models import ConnectorInterfaceReview
from tests.design_lint_fixtures.connector_coverage import uart_header_interface, uart_peer_netlist

pytestmark = [pytest.mark.design_lint, pytest.mark.connector_lint, pytest.mark.power_lint]


@pytest.mark.parametrize("role", ("supply", "return"))
@pytest.mark.parametrize("case", ("common", "split", "open", "no-role"))
@pytest.mark.parametrize("required", (False, True))
def test_common_power_roles(role: str, case: str, required: bool) -> None:
    base = uart_header_interface("uart")
    interface = base.model_copy(
        update={
            "pins": (
                base.pins[0].model_copy(update={"role": role}),
                base.pins[1].model_copy(update={"role": "signal" if case == "no-role" else role}),
                base.pins[2].model_copy(update={"role": "signal"}),
            )
        }
    )
    observed = uart_peer_netlist()
    nets = {**observed.nets, "COMMON": ("J1.1", "J1.2")}
    nets.pop("UART1_TX")
    nets.pop("UART1_RX")
    if case == "split":
        nets["COMMON"] = ("J1.1",)
        nets["OTHER"] = ("J1.2",)
    elif case == "open":
        nets["COMMON"] = ("J1.1",)
    elif case == "no-role":
        interface = interface.model_copy(
            update={
                "pins": tuple(pin.model_copy(update={"role": "signal"}) for pin in interface.pins)
            }
        )
    observed = observed.model_copy(update={"nets": nets})
    review = ConnectorInterfaceReview(
        reference="J1",
        disposition="interface",
        basis="Synthetic common rail",
        interface_id="uart",
        pin_map={"1": "1", "2": "2", "3": "3"},
        require_common_supply=required and role == "supply",
        require_common_return=required and role == "return",
    )
    report = evaluate(observed, ("uart",), (review,), {"uart": interface})
    entry = next(item for item in report.entries if item.reference == "J1")
    assert (entry.status == "COVERED") == (not required or case == "common")
    if required and case != "common":
        assert any("native net" in issue or "mapped" in issue for issue in entry.issues)
