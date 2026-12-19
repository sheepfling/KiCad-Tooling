"""Authored exact assignments constrain transitive common-net rules."""

import pytest
from pydantic import ValidationError

from kicad_tooling.hwrepo.pin_connectivity_models import (
    PinConnectivityAnalysis,
    PinRelationshipRule,
)
from tests.electrical_contract_consistency_support import (
    component_voltage_ratings,
    component_voltage_requirement,
    electrical_analysis_contract,
    grounding_requirement,
    pin_connectivity_requirement,
    pin_relationship_rule,
)
from tests.electrical_power_connectivity_support import power_connectivity_requirement

pytestmark = [pytest.mark.design_lint, pytest.mark.evidence_lint, pytest.mark.return_path_lint]


@pytest.mark.parametrize("reverse", (False, True))
def test_grounding_conflicts_through_unassigned_intermediate_pin(reverse: bool) -> None:
    rules = (
        pin_relationship_rule("first", "common_net", ("J1.1", "J2.1")),
        pin_relationship_rule("second", "common_net", ("j2.1", "J3.1")),
    )
    with pytest.raises(ValidationError, match="conflict through common-net relationships"):
        electrical_analysis_contract(
            grounding_requirement(("RETURN_A", ("J1.1",)), ("RETURN_B", ("J3.1",))),
            pin_connectivity_requirement(*(tuple(reversed(rules)) if reverse else rules)),
        )


def test_transitive_common_net_matches_exact_grounding_control() -> None:
    rules = PinConnectivityAnalysis(
        basis="Synthetic",
        rules=(
            PinRelationshipRule(
                id="first", basis="Synthetic", topology="common_net", pins=("J1.1", "J2.1")
            ),
            PinRelationshipRule(
                id="second", basis="Synthetic", topology="common_net", pins=("J2.1", "J3.1")
            ),
        ),
    )
    assert electrical_analysis_contract(grounding_requirement(("RETURN", ("J1.1", "J3.1"))), rules)


def test_ground_and_rating_assignments_conflict_through_intermediate() -> None:
    with pytest.raises(ValidationError, match="Combined exact pin/net"):
        electrical_analysis_contract(
            grounding_requirement(("RETURN", ("J1.1",))),
            pin_connectivity_requirement(
                pin_relationship_rule("first", "common_net", ("J1.1", "J2.1")),
                pin_relationship_rule("second", "common_net", ("J2.1", "U50.1")),
            ),
            component_voltage_ratings=component_voltage_ratings(
                component_voltage_requirement("U50", ("SUPPLY", "OTHER"))
            ),
        )


def test_optional_power_sources_must_have_one_compatible_alternative() -> None:
    relationships = pin_connectivity_requirement(
        pin_relationship_rule("first", "common_net", ("J40.1", "U50.1")),
        pin_relationship_rule("second", "common_net", ("J41.1", "U50.2")),
    )
    ratings = component_voltage_ratings(component_voltage_requirement("U50", ("SUPPLY", "OTHER")))
    with pytest.raises(ValidationError, match="no compatible endpoint combination"):
        electrical_analysis_contract(
            grounding_requirement(("RETURN", ("J99.1",))),
            relationships,
            power_connectivity_requirement(source_selection="any"),
            component_voltage_ratings=ratings,
        )


def test_optional_sources_respect_ratings_without_pin_relationships() -> None:
    ratings = component_voltage_ratings(
        component_voltage_requirement("J40", ("OTHER", "RETURN")).model_copy(
            update={
                "expected_symbol": "Synthetic:PowerInput",
                "expected_footprint": "Connector_BarrelJack:BarrelJack_Horizontal",
            }
        )
    )
    contract = electrical_analysis_contract(
        grounding_requirement(("RETURN", ("J99.1",))),
        None,
        power_connectivity_requirement(source_selection="any"),
        component_voltage_ratings=ratings,
    )
    assert contract.power_connectivity is not None
    blocked = component_voltage_ratings(
        component_voltage_requirement("J41", ("OTHER", "RETURN")).model_copy(
            update={
                "expected_symbol": "Synthetic:PowerInput",
                "expected_footprint": "Connector_Generic:Conn_01x02",
            }
        )
    )
    with pytest.raises(ValidationError, match="no compatible endpoint combination"):
        electrical_analysis_contract(
            grounding_requirement(("OTHER", ("J40.1",))),
            None,
            power_connectivity_requirement(source_selection="any"),
            component_voltage_ratings=blocked,
        )


def test_optional_source_respects_unconnected_relationship() -> None:
    relationships = pin_connectivity_requirement(
        pin_relationship_rule("open-a", "unconnected", ("J40.1",)),
        pin_relationship_rule("open-b", "unconnected", ("J41.1",)),
    )
    with pytest.raises(ValidationError, match="every alternative endpoint conflicts"):
        electrical_analysis_contract(
            grounding_requirement(("RETURN", ("J99.1",))),
            relationships,
            power_connectivity_requirement(source_selection="any"),
        )
