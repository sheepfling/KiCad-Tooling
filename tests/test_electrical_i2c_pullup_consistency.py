"""Keep mapped I2C array pins aligned with authored electrical maps."""

from __future__ import annotations

import pytest
from pydantic import ValidationError

from kicad_tooling.hwrepo.analysis_state_models import AnalysisNotApplicable, AnalysisPending
from kicad_tooling.hwrepo.i2c_pullup_models import I2cPullupAnalysis
from kicad_tooling.hwrepo.power_connectivity_models import (
    PowerConnectivityAnalysis,
    PowerPinEndpointRequirement,
)
from tests.electrical_contract_consistency_support import (
    component_voltage_ratings,
    component_voltage_requirement,
    electrical_analysis_contract,
    grounding_requirement,
)
from tests.electrical_i2c_support import i2c_pullup_array_requirement
from tests.electrical_power_connectivity_support import power_connectivity_requirement

pytestmark = [
    pytest.mark.design_lint,
    pytest.mark.interface_lint,
    pytest.mark.power_lint,
    pytest.mark.evidence_lint,
]


def _power_map_with_array_rail_pin() -> PowerConnectivityAnalysis:
    power = power_connectivity_requirement()
    rail = power.rails[0]
    load = rail.loads[0]
    array_pin = PowerPinEndpointRequirement(
        id="pullup-array-rail",
        reference="RN1",
        symbol="Synthetic:ResistorArray",
        footprint="Synthetic:RA4",
        pins=("RN1.2",),
    )
    updated_load = load.model_copy(update={"endpoints": (array_pin, *load.endpoints)})
    updated_rail = rail.model_copy(update={"loads": (updated_load, *rail.loads[1:])})
    return power.model_copy(update={"rails": (updated_rail, *power.rails[1:])})


def test_i2c_array_pin_net_cannot_conflict_with_grounding_map() -> None:
    with pytest.raises(ValidationError) as error:
        electrical_analysis_contract(
            grounding_requirement(("OTHER_DOMAIN", ("rn1.2",))),
            None,
            i2c_pullups=i2c_pullup_array_requirement(),
        )

    message = str(error.value)
    assert "Exact pin/net and grounding requirements conflict" in message
    assert "RN1.2" in message
    assert "I2C pull-up array 'RN1' channel 'sda' rail map" in message
    assert "'+3V3'" in message
    assert "'OTHER_DOMAIN'" in message


def test_i2c_array_pin_net_cannot_conflict_with_mandatory_power_map() -> None:
    with pytest.raises(ValidationError) as error:
        electrical_analysis_contract(
            grounding_requirement(("UNUSED", ("J99.1",))),
            None,
            power_connectivity=_power_map_with_array_rail_pin(),
            i2c_pullups=i2c_pullup_array_requirement(),
        )

    message = str(error.value)
    assert "Exact pin/net and power-connectivity requirements conflict" in message
    assert "RN1.2" in message
    assert "I2C pull-up array 'RN1' channel 'sda' rail map" in message
    assert "'+3V3'" in message
    assert "'VIN_IN'" in message


def test_i2c_array_pin_net_cannot_conflict_with_component_rating_map() -> None:
    with pytest.raises(ValidationError) as error:
        electrical_analysis_contract(
            grounding_requirement(("UNUSED", ("J99.1",))),
            None,
            component_voltage_ratings=component_voltage_ratings(
                component_voltage_requirement("RN1", ("I2C_SDA", "OTHER_RAIL"))
            ),
            i2c_pullups=i2c_pullup_array_requirement(),
        )

    message = str(error.value)
    assert "Exact pin/net requirements conflict for pin 'RN1.2'" in message
    assert "component voltage rating 'rn1-voltage'" in message
    assert "I2C pull-up array 'RN1' channel 'sda' rail map" in message


@pytest.mark.parametrize(
    "unresolved",
    (
        AnalysisPending(reason="Synthetic I2C pull-up map is pending."),
        AnalysisNotApplicable(
            mode="not_applicable",
            reason="Synthetic fixture does not use mapped I2C pull-up arrays.",
        ),
    ),
)
def test_unresolved_i2c_map_does_not_create_pin_net_assignments(
    unresolved: AnalysisPending | AnalysisNotApplicable,
) -> None:
    contract = electrical_analysis_contract(
        grounding_requirement(("OTHER_DOMAIN", ("RN1.2",))),
        None,
        i2c_pullups=unresolved,
    )

    assert contract.i2c_pullups is unresolved


def test_i2c_array_accepts_matching_component_rating_pin_nets() -> None:
    contract = electrical_analysis_contract(
        grounding_requirement(("UNUSED", ("J99.1",))),
        None,
        component_voltage_ratings=component_voltage_ratings(
            component_voltage_requirement("RN1", ("I2C_SDA", "+3V3"))
        ),
        i2c_pullups=i2c_pullup_array_requirement(),
    )

    assert isinstance(contract.i2c_pullups, I2cPullupAnalysis)
