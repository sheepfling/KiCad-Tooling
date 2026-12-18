"""Reviewed connector supplies and returns must remain on separate nets."""

import pytest

from kicad_tooling.hwrepo.connector_coverage import evaluate
from kicad_tooling.hwrepo.models import ConnectorInterfaceReview
from tests.design_lint_fixtures.connector_coverage import uart_header_interface, uart_peer_netlist

pytestmark = [pytest.mark.design_lint, pytest.mark.connector_lint, pytest.mark.power_lint]


@pytest.mark.parametrize("case", ("separate", "shorted", "open", "missing-role"))
@pytest.mark.parametrize("required", (False, True))
def test_separate_power_roles(case: str, required: bool) -> None:
    interface = uart_header_interface("uart")
    interface = interface.model_copy(
        update={
            "pins": (
                interface.pins[0].model_copy(
                    update={"role": "supply" if case != "missing-role" else "signal"}
                ),
                interface.pins[1],
                interface.pins[2].model_copy(update={"role": "return"}),
            )
        }
    )
    observed = uart_peer_netlist()
    nets = dict(observed.nets)
    if case in {"shorted", "open"}:
        nets.pop("UART1_TX")
        if case == "shorted":
            nets["GND"] += ("J1.1",)
    observed = observed.model_copy(update={"nets": nets})
    review = ConnectorInterfaceReview(
        reference="J1",
        disposition="interface",
        basis="Synthetic power separation",
        interface_id="uart",
        pin_map={"1": "1", "2": "2", "3": "3"},
        require_separate_power_roles=required,
    )
    report = evaluate(observed, ("uart",), (review,), {"uart": interface})
    entry = next(item for item in report.entries if item.reference == "J1")
    assert (entry.status == "COVERED") == (not required or case == "separate")
    if required and case != "separate":
        assert any("native net" in issue or "mapped supply role" in issue for issue in entry.issues)
