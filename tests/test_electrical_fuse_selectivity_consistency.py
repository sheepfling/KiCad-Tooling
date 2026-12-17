"""Check authored upstream fuse pins against other electrical requirements."""

import pytest
from pydantic import ValidationError

from tests.electrical_contract_consistency_support import (
    component_power_ratings,
    component_power_requirement,
    component_voltage_ratings,
    component_voltage_requirement,
    electrical_analysis_contract,
    grounding_requirement,
)
from tests.electrical_power_connectivity_support import power_connectivity_requirement
from tests.test_fuse_interrupting import fuse_rating
from tests.test_fuse_selectivity import selectivity

pytestmark = [
    pytest.mark.design_lint,
    pytest.mark.component_lint,
    pytest.mark.power_lint,
    pytest.mark.evidence_lint,
]


def _power_ratings():
    requirement = component_power_requirement("F1", ("VIN", "FUSED")).model_copy(
        update={
            "expected_symbol": "Device:Fuse",
            "fuse_interrupting": fuse_rating().model_copy(update={"selectivity": selectivity()}),
        }
    )
    return component_power_ratings(requirement)


def test_upstream_fuse_conflicts_with_grounding():
    with pytest.raises(ValidationError, match="upstream fuse selectivity"):
        electrical_analysis_contract(
            grounding_requirement(("OTHER", ("F2.1",))),
            None,
            component_power_ratings=_power_ratings(),
        )


def test_upstream_fuse_conflicts_with_another_rating():
    with pytest.raises(ValidationError, match="Exact pin/net requirements conflict for pin 'F2.2'"):
        electrical_analysis_contract(
            grounding_requirement(("UNUSED", ("J99.1",))),
            None,
            component_power_ratings=_power_ratings(),
            component_voltage_ratings=component_voltage_ratings(
                component_voltage_requirement("F2", ("SOURCE", "OTHER"))
            ),
        )


def test_upstream_fuse_accepts_matching_assignments():
    electrical_analysis_contract(
        grounding_requirement(("SOURCE", ("F2.1",))),
        None,
        component_power_ratings=_power_ratings(),
        component_voltage_ratings=component_voltage_ratings(
            component_voltage_requirement("F2", ("SOURCE", "VIN"))
        ),
    )


def test_upstream_fuse_conflicts_with_mandatory_power():
    # The synthetic power fixture assigns U40.1 to VIN_IN.
    mapped = selectivity().model_copy(
        update={"upstream_reference": "U40", "upstream_pins": ("U40.1", "U40.2")}
    )
    requirement = component_power_requirement("F1", ("VIN", "FUSED")).model_copy(
        update={
            "expected_symbol": "Device:Fuse",
            "fuse_interrupting": fuse_rating().model_copy(update={"selectivity": mapped}),
        }
    )
    with pytest.raises(
        ValidationError, match="Exact pin/net and power-connectivity requirements conflict"
    ):
        electrical_analysis_contract(
            grounding_requirement(("UNUSED", ("J99.1",))),
            None,
            power_connectivity_requirement(),
            component_power_ratings=component_power_ratings(requirement),
        )
