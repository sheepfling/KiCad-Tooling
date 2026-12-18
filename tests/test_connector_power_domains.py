"""Common power requirements partition contacts by reviewed role and domain."""

import pytest

from kicad_tooling.hwrepo.connector_coverage import evaluate
from kicad_tooling.hwrepo.models import ConnectorInterfaceReview
from tests.design_lint_fixtures.connector_coverage import uart_header_interface, uart_peer_netlist

pytestmark = [pytest.mark.design_lint, pytest.mark.connector_lint, pytest.mark.power_lint]


@pytest.mark.parametrize(
    "case", ("separate-domains", "same-domain-split", "same-domain-common", "open")
)
@pytest.mark.parametrize("required", (False, True))
def test_common_power_domains(case: str, required: bool) -> None:
    base = uart_header_interface("uart")
    interface = base.model_copy(
        update={
            "pins": (
                base.pins[0].model_copy(update={"role": "supply", "voltage_domain": "rail-a"}),
                base.pins[1].model_copy(
                    update={
                        "role": "supply",
                        "voltage_domain": "rail-b" if case == "separate-domains" else "rail-a",
                    }
                ),
                base.pins[2].model_copy(update={"role": "return", "voltage_domain": "return"}),
            )
        }
    )
    observed = uart_peer_netlist()
    nets = dict(observed.nets)
    if case == "same-domain-common":
        nets["UART1_TX"] += ("J1.2",)
        nets.pop("UART1_RX")
    elif case == "open":
        nets.pop("UART1_RX")
    observed = observed.model_copy(update={"nets": nets})
    review = ConnectorInterfaceReview(
        reference="J1",
        disposition="interface",
        basis="Synthetic rail domains",
        interface_id="uart",
        pin_map={"1": "1", "2": "2", "3": "3"},
        require_common_power_domains=required,
    )
    report = evaluate(observed, ("uart",), (review,), {"uart": interface})
    entry = next(item for item in report.entries if item.reference == "J1")
    assert (entry.status == "COVERED") == (
        not required or case in {"separate-domains", "same-domain-common"}
    )
    if required and case == "same-domain-split":
        assert any("domain rail-a" in issue for issue in entry.issues)
