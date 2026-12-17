"""Synthetic series-fuse selectivity and identity controls."""

import pytest
from pydantic import ValidationError

from kicad_tooling.hwrepo.component_power_ratings import component_power_rating_checks
from kicad_tooling.hwrepo.fuse_selectivity_models import FuseSelectivity
from kicad_tooling.hwrepo.netlist_contract_models import ComponentContract
from tests.test_fuse_interrupting import fuse_netlist, fuse_rating, fuse_spec

pytestmark = [pytest.mark.design_lint, pytest.mark.component_lint, pytest.mark.power_lint]


def selectivity():
    return FuseSelectivity(
        upstream_reference="F2",
        upstream_footprint="Fuse:Upstream",
        upstream_part_id="FUSE-UP",
        upstream_pins=("F2.1", "F2.2"),
        upstream_nets=("SOURCE", "VIN"),
        upstream_rated_circuit_kind="DC",
        upstream_rated_voltage_v=32,
        upstream_interrupting_current_a=600,
        minimum_fault_current_a=100,
        maximum_fault_current_a=500,
        curve_minimum_current_a=100,
        curve_maximum_current_a=500,
        maximum_downstream_total_a2s=10,
        minimum_upstream_pre_arcing_a2s=11,
        path_basis="Synthetic series path",
        fault_basis="Synthetic fault range",
        downstream_curve_basis="Synthetic maximum total clearing curve",
        upstream_curve_basis="Synthetic minimum pre-arcing curve",
        matching_conditions_basis="Synthetic matched conditions",
    )


def selectivity_netlist():
    observed = fuse_netlist()
    return observed.model_copy(
        update={
            "components": {
                **observed.components,
                "F2": ComponentContract(value="Fuse", footprint="Fuse:Upstream", part_id="FUSE-UP"),
            },
            "component_symbols": {**observed.component_symbols, "F2": "Device:Fuse"},
            "component_pin_numbers": {**observed.component_pin_numbers, "F2": ("1", "2")},
            "nets": {**observed.nets, "SOURCE": ("F2.1",), "VIN": ("F2.2", "F1.1")},
        }
    )


@pytest.mark.parametrize(
    ("change", "scope", "energy"),
    [
        ({}, "PASS", "PASS"),
        ({"maximum_downstream_total_a2s": 11}, "PASS", "FAIL"),
        ({"curve_minimum_current_a": 101}, "FAIL", "NOT_APPLICABLE"),
        ({"upstream_interrupting_current_a": 499}, "FAIL", "NOT_APPLICABLE"),
    ],
)
def test_selectivity_bounds(change, scope, energy):
    rating = fuse_rating().model_copy(
        update={"selectivity": selectivity().model_copy(update=change)}
    )
    checks = component_power_rating_checks(fuse_spec(rating), selectivity_netlist())
    for name, expected in (("path", "PASS"), ("scope", scope), ("energy", energy)):
        assert (
            next(c for c in checks if c.id.endswith("/fuse-selectivity-" + name)).status == expected
        )


def test_selectivity_requires_fitted_upstream():
    rating = fuse_rating().model_copy(update={"selectivity": selectivity()})
    observed = selectivity_netlist().model_copy(update={"dnp_components": ("F2",)})
    checks = component_power_rating_checks(fuse_spec(rating), observed)
    assert next(c for c in checks if c.id.endswith("/fuse-selectivity-path")).status == "FAIL"
    assert (
        next(c for c in checks if c.id.endswith("/fuse-selectivity-energy")).status
        == "NOT_APPLICABLE"
    )


def test_selectivity_rejects_invalid_mapping():
    for change in ({"upstream_pins": ("F2.1", "F3.2")}, {"minimum_fault_current_a": 501}):
        with pytest.raises(ValidationError):
            FuseSelectivity.model_validate({**selectivity().model_dump(), **change})
