"""Explicitly separated connector domains cannot share a native net."""

import pytest

from kicad_tooling.hwrepo.connector_coverage import evaluate
from kicad_tooling.hwrepo.models import ConnectorInterfaceReview
from tests.design_lint_fixtures.connector_coverage import uart_header_interface, uart_peer_netlist

pytestmark = [pytest.mark.design_lint, pytest.mark.connector_lint, pytest.mark.power_lint]


@pytest.mark.parametrize("case", ("distinct", "joined", "same-domain", "open", "no-role"))
@pytest.mark.parametrize("required", (False, True))
def test_separate_power_domains(case: str, required: bool) -> None:
    base = uart_header_interface("uart")
    interface = base.model_copy(
        update={
            "pins": (
                base.pins[0].model_copy(
                    update={
                        "role": "signal" if case == "no-role" else "supply",
                        "voltage_domain": "rail-a",
                    }
                ),
                base.pins[1],
                base.pins[2].model_copy(
                    update={
                        "role": "signal" if case == "no-role" else "return",
                        "voltage_domain": "rail-a" if case == "same-domain" else "rail-b",
                    }
                ),
            )
        }
    )
    observed = uart_peer_netlist()
    nets = dict(observed.nets)
    if case in {"joined", "same-domain"}:
        nets["GND"] += ("J1.1",)
        nets.pop("UART1_TX")
    elif case == "open":
        nets.pop("UART1_TX")
    observed = observed.model_copy(update={"nets": nets})
    review = ConnectorInterfaceReview(
        reference="J1",
        disposition="interface",
        basis="Synthetic domain isolation",
        interface_id="uart",
        pin_map={"1": "1", "2": "2", "3": "3"},
        require_separate_power_domains=required,
    )
    report = evaluate(observed, ("uart",), (review,), {"uart": interface})
    entry = next(item for item in report.entries if item.reference == "J1")
    assert (entry.status == "COVERED") == (not required or case in {"distinct", "same-domain"})
    if required and case == "joined":
        assert any("joins reviewed power domains" in issue for issue in entry.issues)
