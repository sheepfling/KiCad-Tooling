"""Keep MOSFET stress pin/net maps consistent with other electrical contracts."""

from __future__ import annotations

import pytest
from pydantic import ValidationError

from kicad_tooling.hwrepo.analysis_state_models import AnalysisNotApplicable, AnalysisPending
from kicad_tooling.hwrepo.component_rating_models import ComponentVoltageRatingAnalysis
from kicad_tooling.hwrepo.mosfet_stress_models import MosfetStressAnalysis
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
from tests.electrical_power_connectivity_support import power_connectivity_requirement
from tests.test_mosfet_stress import requirement as mosfet_stress_requirement

pytestmark = [
    pytest.mark.design_lint,
    pytest.mark.component_lint,
    pytest.mark.evidence_lint,
    pytest.mark.power_lint,
    pytest.mark.return_path_lint,
]


def _power_connectivity_with_mosfet_drain() -> PowerConnectivityAnalysis:
    power = power_connectivity_requirement()
    rail = power.rails[0]
    load = rail.loads[0]
    mosfet_drain = PowerPinEndpointRequirement(
        id="mosfet-drain",
        reference="Q1",
        symbol="Synthetic:Q_NMOS_GDS",
        footprint="Synthetic:TO-220",
        pins=("Q1.1",),
    )
    updated_load = load.model_copy(update={"endpoints": (mosfet_drain,)})
    updated_rail = rail.model_copy(update={"loads": (updated_load,)})
    return power.model_copy(update={"rails": (updated_rail,)})


def _mosfet_requirement_at(reference: str, drain_net: str) -> MosfetStressAnalysis:
    original = mosfet_stress_requirement()
    requirement = original.requirements[0].model_copy(
        update={
            "id": f"{reference.casefold()}-stress",
            "reference": reference,
            "drain_pin": f"{reference}.1",
            "drain_net": drain_net,
            "gate_pin": f"{reference}.2",
            "source_pin": f"{reference}.3",
        }
    )
    return original.model_copy(update={"requirements": (requirement,)})


def test_mosfet_stress_pin_nets_cannot_conflict_with_grounding() -> None:
    with pytest.raises(ValidationError) as error:
        electrical_analysis_contract(
            grounding_requirement(("OTHER_RETURN", ("Q1.3",))),
            None,
            mosfet_stress=mosfet_stress_requirement(),
        )

    message = str(error.value)
    assert "Exact pin/net and grounding requirements conflict" in message
    assert "Q1.3" in message
    assert "MOSFET stress source map 'switch-q1'" in message
    assert "'S_NET'" in message
    assert "'OTHER_RETURN'" in message


def test_mosfet_stress_gate_net_cannot_conflict_with_grounding() -> None:
    with pytest.raises(ValidationError) as error:
        electrical_analysis_contract(
            grounding_requirement(("OTHER_GATE", ("Q1.2",))),
            None,
            mosfet_stress=mosfet_stress_requirement(),
        )

    message = str(error.value)
    assert "Exact pin/net and grounding requirements conflict" in message
    assert "Q1.2" in message
    assert "MOSFET stress gate map 'switch-q1'" in message
    assert "'G_NET'" in message
    assert "'OTHER_GATE'" in message


def test_mosfet_stress_pin_nets_cannot_conflict_with_mandatory_power_endpoints() -> None:
    with pytest.raises(ValidationError) as error:
        electrical_analysis_contract(
            grounding_requirement(("UNUSED", ("J99.1",))),
            None,
            _power_connectivity_with_mosfet_drain(),
            mosfet_stress=_mosfet_requirement_at("Q1", "OTHER"),
        )

    message = str(error.value)
    assert "Exact pin/net and power-connectivity requirements conflict" in message
    assert "Q1.1" in message
    assert "MOSFET stress drain map 'q1-stress'" in message
    assert "'OTHER'" in message
    assert "'VIN_IN'" in message


def test_mosfet_stress_and_component_rating_maps_cannot_assign_different_nets() -> None:
    device = mosfet_stress_requirement().requirements[0]
    with pytest.raises(ValidationError) as error:
        electrical_analysis_contract(
            grounding_requirement(("UNUSED", ("J99.1",))),
            None,
            component_voltage_ratings=component_voltage_ratings(
                component_voltage_requirement("Q1", ("OTHER", "G_NET")).model_copy(
                    update={
                        "expected_symbol": device.expected_symbol,
                        "expected_footprint": device.expected_footprint,
                        "expected_part_id": device.expected_part_id,
                    }
                )
            ),
            mosfet_stress=mosfet_stress_requirement(),
        )

    message = str(error.value)
    assert "Exact pin/net requirements conflict for pin 'Q1.1'" in message
    assert "component voltage rating 'q1-voltage'" in message
    assert "MOSFET stress drain map 'switch-q1'" in message


def test_mosfet_stress_maps_accept_matching_exact_ground_and_rating_nets() -> None:
    device = mosfet_stress_requirement().requirements[0]
    contract = electrical_analysis_contract(
        grounding_requirement(
            ("D_NET", ("Q1.1",)),
            ("G_NET", ("Q1.2",)),
            ("S_NET", ("Q1.3",)),
        ),
        None,
        component_voltage_ratings=component_voltage_ratings(
            component_voltage_requirement("Q1", ("D_NET", "G_NET")).model_copy(
                update={
                    "expected_symbol": device.expected_symbol,
                    "expected_footprint": device.expected_footprint,
                    "expected_part_id": device.expected_part_id,
                }
            )
        ),
        mosfet_stress=mosfet_stress_requirement(),
    )

    assert isinstance(contract.mosfet_stress, MosfetStressAnalysis)
    assert isinstance(contract.component_voltage_ratings, ComponentVoltageRatingAnalysis)


@pytest.mark.parametrize(
    "state",
    (
        AnalysisPending(reason="Synthetic MOSFET stress map is pending."),
        AnalysisNotApplicable(
            mode="not_applicable",
            reason="Synthetic project has no in-scope MOSFET stress requirement.",
        ),
    ),
)
def test_pending_or_not_applicable_mosfet_map_does_not_invent_conflicts(
    state: AnalysisPending | AnalysisNotApplicable,
) -> None:
    contract = electrical_analysis_contract(
        grounding_requirement(("OTHER", ("Q1.1",))),
        None,
        mosfet_stress=state,
    )

    assert contract.mosfet_stress is state
