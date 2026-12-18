"""A mapped power contact needs a fitted peer when the project requests one."""

import pytest

from kicad_tooling.hwrepo.connector_coverage import evaluate
from kicad_tooling.hwrepo.models import ComponentContract, ConnectorInterfaceReview
from tests.design_lint_fixtures.connector_coverage import uart_header_interface, uart_peer_netlist

pytestmark = [pytest.mark.design_lint, pytest.mark.connector_lint, pytest.mark.return_path_lint]


@pytest.mark.parametrize(
    "peer",
    (
        "fitted",
        "dnp",
        "same-component",
        "absent",
        "virtual",
        "ambiguous",
        "open",
        "missing-pin",
        "spelling",
    ),
)
def test_external_power_peer_is_opt_in(peer):
    observed = uart_peer_netlist()
    nets = {**observed.nets, "GND": ("J1.3",)}
    if peer == "fitted" or peer == "dnp":
        nets["GND"] += ("U1.1",)
    elif peer == "same-component":
        nets["GND"] += ("J1.4",)
    elif peer == "virtual":
        nets["GND"] += ("#PWR01.1",)
    elif peer in {"ambiguous", "open", "missing-pin", "spelling"}:
        nets["GND"] += ("U1.1",)
        if peer == "ambiguous":
            nets["OTHER"] = ("U1.1",)
        if peer == "spelling":
            nets["OTHER"] = ("u1.1",)
    observed = observed.model_copy(
        update={
            "nets": nets,
            "components": {
                "U1": ComponentContract(value="Synthetic", footprint="Synthetic:IC"),
                "#PWR01": ComponentContract(value="Synthetic", footprint="Synthetic:Virtual"),
            },
            "component_pin_numbers": {
                **observed.component_pin_numbers,
                "U1": ("2",) if peer == "missing-pin" else ("1",),
                "#PWR01": ("1",),
            },
            "dnp_components": ("U1",) if peer == "dnp" else (),
            "unconnected_nets": {"open": ("U1.1",)} if peer == "open" else {},
        }
    )
    review = ConnectorInterfaceReview(
        reference="J1",
        disposition="interface",
        basis="Synthetic reviewed pinout",
        interface_id="uart",
        pin_map={"1": "1", "2": "2", "3": "3"},
        require_external_power_peer=True,
    )
    report = evaluate(observed, ("uart",), (review,), {"uart": uart_header_interface("uart")})
    entry = next(item for item in report.entries if item.reference == "J1")
    assert (entry.status == "COVERED") == (peer == "fitted")
    if peer != "fitted":
        assert any("J1.3 mapped return" in issue for issue in entry.issues)
