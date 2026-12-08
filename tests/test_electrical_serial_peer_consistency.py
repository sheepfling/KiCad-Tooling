"""Cross-check authored serial peer maps against electrical requirements."""

from __future__ import annotations

import pytest
from pydantic import ValidationError

from kicad_tooling.hwrepo.analysis_state_models import AnalysisNotApplicable, AnalysisPending
from kicad_tooling.hwrepo.electrical_serial_peer_contract_assignments import (
    serial_peer_authored_pin_net_assignments,
)
from kicad_tooling.hwrepo.power_connectivity_models import (
    PowerConnectivityAnalysis,
    PowerConnectivityRailRequirement,
    PowerLoadConnectivityRequirement,
    PowerPinEndpointRequirement,
    PowerSourceGroupRequirement,
)
from tests.electrical_contract_consistency_support import (
    component_voltage_ratings,
    component_voltage_requirement,
    electrical_analysis_contract,
    grounding_requirement,
)
from tests.electrical_serial_support import serial_peer_requirement

pytestmark = [
    pytest.mark.design_lint,
    pytest.mark.evidence_lint,
    pytest.mark.interface_lint,
    pytest.mark.power_lint,
    pytest.mark.return_path_lint,
]


def _power_pin_requirement(pin: str, net: str) -> PowerConnectivityAnalysis:
    reference = pin.rsplit(".", 1)[0]
    return PowerConnectivityAnalysis(
        basis="Synthetic conflicting serial-pin power assignment.",
        rails=(
            PowerConnectivityRailRequirement(
                id="input",
                basis="Synthetic input rail map.",
                net=net,
                source_groups=(
                    PowerSourceGroupRequirement(
                        id="source",
                        basis="Synthetic source endpoint.",
                        selection="all",
                        endpoints=(
                            PowerPinEndpointRequirement(
                                id="mapped-pin",
                                reference=reference,
                                symbol="Synthetic:UartEndpoint",
                                footprint="Connector_Generic:Conn_01x03",
                                pins=(pin,),
                            ),
                        ),
                    ),
                ),
                loads=(
                    PowerLoadConnectivityRequirement(
                        id="load",
                        basis="Synthetic rail load.",
                        endpoints=(
                            PowerPinEndpointRequirement(
                                id="regulator-input",
                                reference="U40",
                                symbol="Synthetic:Regulator",
                                footprint="Package_SO:SOIC-8",
                                pins=("U40.1",),
                            ),
                        ),
                    ),
                ),
            ),
        ),
    )


def test_serial_reference_assignments_cannot_conflict_with_grounding() -> None:
    with pytest.raises(ValidationError) as error:
        electrical_analysis_contract(
            grounding_requirement(("GND", ("U10.3",)), ("CHASSIS", ("U11.3",))),
            None,
            serial_peers=serial_peer_requirement(reference_policy="common_net"),
        )

    message = str(error.value)
    assert "Exact pin/net and grounding requirements conflict for pin 'U11.3'" in message
    assert "serial peer link 'console-link' peer reference pin map" in message
    assert "'GND'" in message
    assert "'CHASSIS'" in message


def test_serial_reference_assignment_cannot_conflict_with_power_connectivity() -> None:
    with pytest.raises(ValidationError) as error:
        electrical_analysis_contract(
            grounding_requirement(("UNUSED", ("J99.1",))),
            None,
            power_connectivity=_power_pin_requirement("U10.3", "VIN_IN"),
            serial_peers=serial_peer_requirement(),
        )

    message = str(error.value)
    assert "Exact pin/net and power-connectivity requirements conflict for pin 'U10.3'" in message
    assert "serial peer link 'console-link' endpoint reference pin map" in message
    assert "'GND'" in message
    assert "'VIN_IN'" in message


def test_serial_signal_assignment_cannot_conflict_with_component_rating() -> None:
    with pytest.raises(ValidationError) as error:
        electrical_analysis_contract(
            grounding_requirement(("UNUSED", ("J99.1",))),
            None,
            component_voltage_ratings=component_voltage_ratings(
                component_voltage_requirement(
                    "U10", ("OTHER_TX", "UART_RX"), pins=("U10.1", "U10.2")
                )
            ),
            serial_peers=serial_peer_requirement(),
        )

    message = str(error.value)
    assert "Exact pin/net requirements conflict for pin 'U10.1'" in message
    assert "serial peer link 'console-link' endpoint TX pin map" in message
    assert "'UART_TX'" in message
    assert "'OTHER_TX'" in message


@pytest.mark.parametrize("reference_policy", ("common_net", "separate_nets", "bonded"))
def test_valid_serial_reference_domains_remain_as_authored(reference_policy: str) -> None:
    requirement = serial_peer_requirement(reference_policy=reference_policy)
    grounding = (
        grounding_requirement(("GND", ("U10.3", "U11.3")))
        if reference_policy == "common_net"
        else grounding_requirement(("GND_A", ("U10.3",)), ("GND_B", ("U11.3",)))
    )
    contract = electrical_analysis_contract(
        grounding,
        None,
        serial_peers=requirement,
    )

    assert contract.serial_peers == requirement


def test_serial_assignments_include_shifted_endpoints_bridge_and_reference_bond() -> None:
    requirement = serial_peer_requirement(
        peer_mode="level_shifted",
        reference_policy="bonded",
        peer_logic_domain="logic-5v",
    )

    assignments = serial_peer_authored_pin_net_assignments(requirement)

    assert {item.pin: item.net for item in assignments} == {
        "U10.1": "UART_A_TX",
        "U10.2": "UART_A_RX",
        "U10.3": "GND_A",
        "U11.1": "UART_B_TX",
        "U11.2": "UART_B_RX",
        "U11.3": "GND_B",
        "U9.1": "UART_A_TX",
        "U9.2": "UART_B_RX",
        "U9.3": "UART_B_TX",
        "U9.4": "UART_A_RX",
        "R3.1": "GND_A",
        "R3.2": "GND_B",
    }


def test_external_serial_peer_does_not_invent_remote_assignments() -> None:
    requirement = serial_peer_requirement(peer_mode="external")

    assignments = serial_peer_authored_pin_net_assignments(requirement)

    assert {item.pin for item in assignments} == {"U10.1", "U10.2", "U10.3"}


@pytest.mark.parametrize(
    "unresolved",
    (
        AnalysisPending(reason="Synthetic serial peer review is pending."),
        AnalysisNotApplicable(
            mode="not_applicable", reason="Synthetic project has no serial peer."
        ),
    ),
)
def test_unresolved_serial_map_does_not_create_pin_net_assignments(
    unresolved: AnalysisPending | AnalysisNotApplicable,
) -> None:
    contract = electrical_analysis_contract(
        grounding_requirement(("CONFLICT", ("U10.1",))),
        None,
        serial_peers=unresolved,
    )

    assert contract.serial_peers == unresolved
    assert serial_peer_authored_pin_net_assignments(unresolved) == ()
