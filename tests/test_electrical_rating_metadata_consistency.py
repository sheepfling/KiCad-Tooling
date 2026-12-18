"""Authored rating and connectivity metadata must agree on terminal roles."""

import pytest
from pydantic import ValidationError

from tests.electrical_contract_consistency_support import (
    component_power_ratings,
    component_power_requirement,
    component_voltage_ratings,
    component_voltage_requirement,
    electrical_analysis_contract,
    grounding_requirement,
    pin_connectivity_requirement,
    pin_relationship_rule,
)

pytestmark = [pytest.mark.design_lint, pytest.mark.evidence_lint, pytest.mark.power_lint]


@pytest.mark.parametrize(
    "field,first,second",
    (
        ("expected_pin_functions", ("A", "B"), ("B", "A")),
        ("expected_pin_electrical_types", ("passive", "passive"), ("output", "passive")),
    ),
)
def test_rating_families_reject_conflicting_metadata(
    field: str, first: tuple[str, str], second: tuple[str, str]
) -> None:
    voltage = component_voltage_requirement("R50", ("SIGNAL", "RETURN")).model_copy(
        update={field: first}
    )
    power = component_power_requirement("R50", ("SIGNAL", "RETURN")).model_copy(
        update={field: second}
    )
    with pytest.raises(ValidationError, match="Conflicting reviewed"):
        electrical_analysis_contract(
            grounding_requirement(("RETURN", ("R50.2",))),
            None,
            component_voltage_ratings=component_voltage_ratings(voltage),
            component_power_ratings=component_power_ratings(power),
        )


def test_rating_and_pin_relationship_metadata_must_agree() -> None:
    power = component_power_requirement("R50", ("SIGNAL", "RETURN")).model_copy(
        update={"expected_pin_functions": ("A", "B")}
    )
    rule = pin_relationship_rule("terminal", "assigned", ("R50.1",)).model_copy(
        update={"expected_pin_functions": {"R50.1": "B"}}
    )
    with pytest.raises(ValidationError, match="Conflicting reviewed function"):
        electrical_analysis_contract(
            grounding_requirement(("RETURN", ("R50.2",))),
            pin_connectivity_requirement(rule),
            component_power_ratings=component_power_ratings(power),
        )


def test_matching_metadata_is_accepted() -> None:
    voltage = component_voltage_requirement("R50", ("SIGNAL", "RETURN")).model_copy(
        update={"expected_pin_functions": ("A", "B")}
    )
    power = component_power_requirement("R50", ("SIGNAL", "RETURN")).model_copy(
        update={"expected_pin_functions": ("A", "B")}
    )
    contract = electrical_analysis_contract(
        grounding_requirement(("RETURN", ("R50.2",))),
        None,
        component_voltage_ratings=component_voltage_ratings(voltage),
        component_power_ratings=component_power_ratings(power),
    )
    assert contract.component_power_ratings is not None


@pytest.mark.parametrize(
    "field,label",
    (
        ("expected_symbol", "symbol"),
        ("expected_footprint", "footprint"),
        ("expected_part_id", "part ID"),
    ),
)
def test_rating_component_identity_must_agree(field: str, label: str) -> None:
    voltage = component_voltage_requirement("R50", ("SIGNAL", "RETURN"))
    power = component_power_requirement("R50", ("SIGNAL", "RETURN")).model_copy(
        update={field: "Different"}
    )
    with pytest.raises(ValidationError, match=f"Conflicting reviewed {label}"):
        electrical_analysis_contract(
            grounding_requirement(("RETURN", ("R50.2",))),
            None,
            component_voltage_ratings=component_voltage_ratings(voltage),
            component_power_ratings=component_power_ratings(power),
        )


def test_relationship_component_identity_must_match_rating() -> None:
    power = component_power_requirement("R50", ("SIGNAL", "RETURN"))
    rule = pin_relationship_rule("terminal", "assigned", ("R50.1",)).model_copy(
        update={"expected_component_footprints": {"R50": "Different"}}
    )
    with pytest.raises(ValidationError, match="Conflicting reviewed footprint"):
        electrical_analysis_contract(
            grounding_requirement(("RETURN", ("R50.2",))),
            pin_connectivity_requirement(rule),
            component_power_ratings=component_power_ratings(power),
        )
