"""Opt-in completeness checks for fitted IC power-output source decisions."""

from __future__ import annotations

import pytest

from kicad_tooling.hwrepo.electrical_report_models import BoundElectricalInputs
from kicad_tooling.hwrepo.power_connectivity_ic_output_coverage import (
    power_connectivity_ic_output_coverage_check,
    source_bound_power_connectivity_ic_output_coverage_check,
)
from tests.power_connectivity_ic_supply_support import (
    ic_power_output_connectivity_requirement,
    ic_supply_netlist,
)

pytestmark = [pytest.mark.design_lint, pytest.mark.component_lint, pytest.mark.power_lint]


def test_output_coverage_is_opt_in() -> None:
    requirement = ic_power_output_connectivity_requirement().model_copy(
        update={"component_power_output_coverage": "off"}
    )

    result = power_connectivity_ic_output_coverage_check(requirement, ic_supply_netlist())

    assert result.status == "NOT_APPLICABLE"


def test_required_output_coverage_needs_source_bound_project_inputs() -> None:
    result = source_bound_power_connectivity_ic_output_coverage_check(
        ic_power_output_connectivity_requirement(),
        ic_supply_netlist(),
        BoundElectricalInputs(entries=()),
    )

    assert result.status == "NOT_RUN"
    assert "not source-bound" in result.detail


def test_all_fitted_ic_power_outputs_have_source_endpoints() -> None:
    result = power_connectivity_ic_output_coverage_check(
        ic_power_output_connectivity_requirement(), ic_supply_netlist()
    )

    assert result.status == "PASS", result.detail
    assert "2 fitted IC power_out pins" in result.detail
    assert "2 source endpoints" in result.detail


def test_omitted_power_output_endpoint_is_a_coverage_gap() -> None:
    result = power_connectivity_ic_output_coverage_check(
        ic_power_output_connectivity_requirement(omit_source_pin="U40.2"), ic_supply_netlist()
    )

    assert result.status == "NOT_CONFIGURED"
    assert "U40.2" in result.detail
    assert "not an inferred electrical defect" in result.detail


def test_connected_non_source_power_output_needs_an_explicit_disposition() -> None:
    requirement = ic_power_output_connectivity_requirement(
        omit_source_pin="U40.2",
        non_source_reasons={"U40.2": "Synthetic diagnostic output, not a rail source"},
    )

    result = power_connectivity_ic_output_coverage_check(requirement, ic_supply_netlist())

    assert result.status == "PASS", result.detail
    assert "1 explicit non-source dispositions" in result.detail


def test_open_non_source_power_output_can_be_dispositioned_with_a_reason() -> None:
    observed = ic_supply_netlist()
    open_output = "U40.2"
    observed = observed.model_copy(
        update={
            "nets": {
                net: tuple(pin for pin in pins if pin != open_output)
                for net, pins in observed.nets.items()
                if tuple(pin for pin in pins if pin != open_output)
            }
        }
    )
    requirement = ic_power_output_connectivity_requirement(
        omit_source_pin=open_output,
        non_source_reasons={open_output: "Synthetic unused output pin"},
    )

    result = power_connectivity_ic_output_coverage_check(requirement, observed)

    assert result.status == "PASS", result.detail


def test_declared_source_output_needs_one_current_net_assignment() -> None:
    observed = ic_supply_netlist()
    open_output = "U40.2"
    observed = observed.model_copy(
        update={
            "nets": {
                net: tuple(pin for pin in pins if pin != open_output)
                for net, pins in observed.nets.items()
                if tuple(pin for pin in pins if pin != open_output)
            }
        }
    )

    result = power_connectivity_ic_output_coverage_check(
        ic_power_output_connectivity_requirement(), observed
    )

    assert result.status == "NOT_CONFIGURED"
    assert "U40.2 source endpoint does not have one unique current net" in result.detail


def test_source_pin_and_non_source_reason_cannot_both_disposition_one_output() -> None:
    requirement = ic_power_output_connectivity_requirement(
        non_source_reasons={"U40.2": "Synthetic conflicting disposition"}
    )

    result = power_connectivity_ic_output_coverage_check(requirement, ic_supply_netlist())

    assert result.status == "NOT_CONFIGURED"
    assert "both a source endpoint and given a non-source reason" in result.detail


def test_non_source_reason_must_name_a_current_fitted_ic_power_output() -> None:
    requirement = ic_power_output_connectivity_requirement(
        non_source_reasons={"U40.9": "Synthetic stale pin"}
    )

    result = power_connectivity_ic_output_coverage_check(requirement, ic_supply_netlist())

    assert result.status == "NOT_CONFIGURED"
    assert "U40.9" in result.detail
    assert "stale" in result.detail


def test_incomplete_native_pin_type_evidence_does_not_pass() -> None:
    observed = ic_supply_netlist().model_copy(
        update={
            "pin_electrical_types": {
                pin: kind
                for pin, kind in ic_supply_netlist().pin_electrical_types.items()
                if pin != "U40.2"
            }
        }
    )

    result = power_connectivity_ic_output_coverage_check(
        ic_power_output_connectivity_requirement(), observed
    )

    assert result.status == "NOT_CONFIGURED"
    assert "U40.2" in result.detail
    assert "without native electrical types" in result.detail


def test_dnp_ic_outputs_are_outside_fitted_coverage() -> None:
    observed = ic_supply_netlist().model_copy(update={"dnp_components": ("U40",)})
    requirement = ic_power_output_connectivity_requirement(omit_source_pin="U40.2")

    result = power_connectivity_ic_output_coverage_check(requirement, observed)

    assert result.status == "PASS", result.detail
    assert "1 fitted IC power_out pins" in result.detail


def test_connector_power_out_is_outside_the_bounded_ic_candidate_scope() -> None:
    observed = ic_supply_netlist().model_copy(
        update={
            "pin_electrical_types": {
                **ic_supply_netlist().pin_electrical_types,
                "J40.1": "power_out",
            }
        }
    )

    result = power_connectivity_ic_output_coverage_check(
        ic_power_output_connectivity_requirement(), observed
    )

    assert result.status == "PASS", result.detail
    assert "2 fitted IC power_out pins" in result.detail


def test_output_coverage_is_stable_under_native_mapping_order() -> None:
    requirement = ic_power_output_connectivity_requirement()
    observed = ic_supply_netlist()
    reordered = observed.model_copy(
        update={
            "components": dict(reversed(tuple(observed.components.items()))),
            "nets": dict(reversed(tuple(observed.nets.items()))),
            "component_symbols": dict(reversed(tuple(observed.component_symbols.items()))),
            "pin_functions": dict(reversed(tuple(observed.pin_functions.items()))),
            "pin_electrical_types": dict(reversed(tuple(observed.pin_electrical_types.items()))),
            "component_pin_numbers": dict(reversed(tuple(observed.component_pin_numbers.items()))),
        }
    )

    assert power_connectivity_ic_output_coverage_check(
        requirement, observed
    ) == power_connectivity_ic_output_coverage_check(requirement, reordered)
