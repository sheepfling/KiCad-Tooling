"""Cross-check authored RS-485 endpoint pin maps against electrical requirements."""

from __future__ import annotations

import pytest
from pydantic import ValidationError

from kicad_tooling.hwrepo.analysis_state_models import AnalysisNotApplicable, AnalysisPending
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
from tests.electrical_rs485_support import rs485_requirement

pytestmark = [
    pytest.mark.design_lint,
    pytest.mark.interface_lint,
    pytest.mark.power_lint,
    pytest.mark.evidence_lint,
    pytest.mark.return_path_lint,
]


def test_rs485_line_pin_map_cannot_conflict_with_grounding_contract() -> None:
    with pytest.raises(ValidationError) as error:
        electrical_analysis_contract(
            grounding_requirement(("GND", ("U20.1",))),
            None,
            rs485=rs485_requirement(),
        )

    message = str(error.value)
    assert "Exact pin/net and grounding requirements conflict for pin 'U20.1'" in message
    assert "RS-485 bus 'fieldbus' endpoint 'controller' bus_line_1 pin map" in message
    assert "'485_LINE_1'" in message
    assert "'GND'" in message


def test_rs485_control_pin_map_cannot_conflict_with_component_rating_contract() -> None:
    with pytest.raises(ValidationError) as error:
        electrical_analysis_contract(
            grounding_requirement(("UNUSED", ("J99.1",))),
            None,
            component_voltage_ratings=component_voltage_ratings(
                component_voltage_requirement(
                    "U20",
                    ("OTHER_TX", "UART_RX"),
                    pins=("U20.5", "U20.6"),
                )
            ),
            rs485=rs485_requirement(),
        )

    message = str(error.value)
    assert "Exact pin/net requirements conflict for pin 'U20.5'" in message
    assert "RS-485 bus 'fieldbus' endpoint 'controller' driver_input pin map" in message
    assert "'UART_TX'" in message
    assert "'OTHER_TX'" in message


def test_rs485_reference_pin_map_cannot_conflict_with_power_connectivity() -> None:
    power = PowerConnectivityAnalysis(
        basis="Synthetic conflicting rail map.",
        rails=(
            PowerConnectivityRailRequirement(
                id="input",
                basis="Synthetic input contract assigns the connector reference to power.",
                net="VIN_IN",
                source_groups=(
                    PowerSourceGroupRequirement(
                        id="input-source",
                        basis="Synthetic authored source endpoint.",
                        selection="all",
                        endpoints=(
                            PowerPinEndpointRequirement(
                                id="connector-reference",
                                reference="J20",
                                symbol="Synthetic:Rs485Connector",
                                footprint="Connector_Generic:Conn_01x09",
                                pins=("J20.9",),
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
                                id="load-pin",
                                reference="U40",
                                symbol="Synthetic:PowerRegulator",
                                footprint="Package_SO:SOIC-8",
                                pins=("U40.1",),
                            ),
                        ),
                    ),
                ),
            ),
        ),
    )

    with pytest.raises(ValidationError) as error:
        electrical_analysis_contract(
            grounding_requirement(("UNUSED", ("J99.1",))),
            None,
            power_connectivity=power,
            rs485=rs485_requirement(),
        )

    message = str(error.value)
    assert "Exact pin/net and power-connectivity requirements conflict for pin 'J20.9'" in message
    assert "RS-485 bus 'fieldbus' endpoint 'bus-connector' reference pin map" in message
    assert "'GND_BUS'" in message
    assert "'VIN_IN'" in message


def test_matching_isolated_rs485_references_remain_separate() -> None:
    requirement = rs485_requirement(isolated=True)
    contract = electrical_analysis_contract(
        grounding_requirement(
            ("GND_LOGIC", ("U20.9",)),
            ("GND_BUS", ("U20.10", "J20.9")),
        ),
        None,
        component_voltage_ratings=component_voltage_ratings(
            component_voltage_requirement("U20", ("UART_TX", "UART_RX"), pins=("U20.5", "U20.6"))
        ),
        rs485=requirement,
    )

    assert contract.rs485 == requirement


@pytest.mark.parametrize(
    "unresolved",
    (
        AnalysisPending(reason="Synthetic RS-485 map is pending."),
        AnalysisNotApplicable(
            mode="not_applicable",
            reason="Synthetic project has no RS-485 interface.",
        ),
    ),
)
def test_unresolved_rs485_map_does_not_create_pin_net_assignments(
    unresolved: AnalysisPending | AnalysisNotApplicable,
) -> None:
    contract = electrical_analysis_contract(
        grounding_requirement(("CONFLICT", ("U20.1",))),
        None,
        rs485=unresolved,
    )

    assert contract.rs485 is unresolved
