"""Opt-in completeness checks for fitted IC power-input endpoints."""

from __future__ import annotations

import pytest
from pydantic import ValidationError

from kicad_tooling.hwrepo.electrical_report_models import BoundElectricalInputs
from kicad_tooling.hwrepo.power_connectivity_ic_input_coverage import (
    power_connectivity_ic_input_coverage_check,
    source_bound_power_connectivity_ic_input_coverage_check,
)
from kicad_tooling.hwrepo.power_connectivity_models import PowerConnectivityAnalysis
from tests.power_connectivity_ic_supply_support import (
    ic_power_input_connectivity_requirement,
    ic_supply_netlist,
)

pytestmark = [pytest.mark.design_lint, pytest.mark.component_lint, pytest.mark.power_lint]


def test_input_coverage_is_opt_in() -> None:
    requirement = ic_power_input_connectivity_requirement().model_copy(
        update={"component_power_input_coverage": "off"}
    )

    result = power_connectivity_ic_input_coverage_check(requirement, ic_supply_netlist())

    assert result.status == "NOT_APPLICABLE"


def test_required_input_coverage_needs_source_bound_project_inputs() -> None:
    result = source_bound_power_connectivity_ic_input_coverage_check(
        ic_power_input_connectivity_requirement(),
        ic_supply_netlist(),
        BoundElectricalInputs(entries=()),
    )

    assert result.status == "NOT_RUN"
    assert "not source-bound" in result.detail


def test_complete_power_input_map_does_not_require_voltage_range_map() -> None:
    result = power_connectivity_ic_input_coverage_check(
        ic_power_input_connectivity_requirement(), ic_supply_netlist()
    )

    assert result.status == "PASS", result.detail
    assert "2 fitted IC power_in pins" in result.detail
    assert "2 connected endpoints" in result.detail


def test_omitted_power_input_endpoint_is_a_coverage_gap() -> None:
    result = power_connectivity_ic_input_coverage_check(
        ic_power_input_connectivity_requirement(omit_input_pin="U41.1"), ic_supply_netlist()
    )

    assert result.status == "NOT_CONFIGURED"
    assert "U41.1" in result.detail
    assert "not an inferred electrical defect" in result.detail


def test_power_input_cannot_be_misclassified_as_a_source_endpoint() -> None:
    requirement = ic_power_input_connectivity_requirement()
    rail = requirement.rails[0]
    load = rail.loads[0]
    endpoint = next(item for item in load.endpoints if item.pins == ("U41.1",))
    sources = rail.source_groups[0].model_copy(
        update={"endpoints": (*rail.source_groups[0].endpoints, endpoint)}
    )
    loads = load.model_copy(
        update={"endpoints": tuple(item for item in load.endpoints if item is not endpoint)}
    )
    rail = rail.model_copy(update={"source_groups": (sources,), "loads": (loads,)})
    requirement = requirement.model_copy(update={"rails": (rail,)})

    result = power_connectivity_ic_input_coverage_check(requirement, ic_supply_netlist())

    assert result.status == "NOT_CONFIGURED"
    assert "power_in pin U41.1 is declared as a source endpoint" in result.detail


def test_open_power_input_requires_an_exact_reason_and_no_endpoint() -> None:
    observed = ic_supply_netlist()
    open_pin = "U41.1"
    observed = observed.model_copy(
        update={
            "nets": {
                net: tuple(pin for pin in pins if pin != open_pin)
                for net, pins in observed.nets.items()
                if tuple(pin for pin in pins if pin != open_pin)
            }
        }
    )
    requirement = ic_power_input_connectivity_requirement(
        omit_input_pin=open_pin,
        unconnected_reasons={open_pin: "Synthetic reserved supply option"},
    )

    result = power_connectivity_ic_input_coverage_check(requirement, observed)

    assert result.status == "PASS", result.detail
    assert "1 explicit open-pin reasons" in result.detail


def test_open_power_input_without_reason_is_not_silently_accepted() -> None:
    observed = ic_supply_netlist()
    open_pin = "U41.1"
    observed = observed.model_copy(
        update={
            "nets": {
                net: tuple(pin for pin in pins if pin != open_pin)
                for net, pins in observed.nets.items()
                if tuple(pin for pin in pins if pin != open_pin)
            }
        }
    )

    result = power_connectivity_ic_input_coverage_check(
        ic_power_input_connectivity_requirement(omit_input_pin=open_pin), observed
    )

    assert result.status == "NOT_CONFIGURED"
    assert "Open power input U41.1 has no project-authored reason" in result.detail


def test_connected_power_input_cannot_use_an_open_reason() -> None:
    result = power_connectivity_ic_input_coverage_check(
        ic_power_input_connectivity_requirement(
            unconnected_reasons={"U41.1": "Synthetic stale open disposition"}
        ),
        ic_supply_netlist(),
    )

    assert result.status == "NOT_CONFIGURED"
    assert "U41.1 has an open reason but is assigned to a net" in result.detail


def test_stale_open_reason_must_name_a_current_open_power_input() -> None:
    result = power_connectivity_ic_input_coverage_check(
        ic_power_input_connectivity_requirement(
            unconnected_reasons={"U41.9": "Synthetic obsolete pin"}
        ),
        ic_supply_netlist(),
    )

    assert result.status == "NOT_CONFIGURED"
    assert "U41.9" in result.detail
    assert "stale" in result.detail


def test_duplicate_net_assignment_does_not_count_as_current_input_coverage() -> None:
    observed = ic_supply_netlist()
    observed = observed.model_copy(update={"nets": {**observed.nets, "VIN_ALIAS": ("U41.1",)}})

    result = power_connectivity_ic_input_coverage_check(
        ic_power_input_connectivity_requirement(), observed
    )

    assert result.status == "NOT_CONFIGURED"
    assert "U41.1 has multiple current net assignments" in result.detail


def test_open_pin_reasons_require_an_input_or_supply_coverage_mode() -> None:
    requirement = ic_power_input_connectivity_requirement(
        omit_input_pin="U41.1",
        unconnected_reasons={"U41.1": "Synthetic reserved input"},
    )
    enabled = PowerConnectivityAnalysis.model_validate(requirement.model_dump())
    disabled = enabled.model_copy(update={"component_power_input_coverage": "off"})

    assert enabled.component_power_input_coverage == "required"
    with pytest.raises(ValidationError, match="require IC power-input or supply coverage"):
        PowerConnectivityAnalysis.model_validate(disabled.model_dump())


def test_incomplete_native_pin_types_do_not_claim_full_coverage() -> None:
    observed = ic_supply_netlist()
    observed = observed.model_copy(
        update={
            "pin_electrical_types": {
                pin: kind for pin, kind in observed.pin_electrical_types.items() if pin != "U41.1"
            }
        }
    )

    result = power_connectivity_ic_input_coverage_check(
        ic_power_input_connectivity_requirement(), observed
    )

    assert result.status == "NOT_CONFIGURED"
    assert "U41.1" in result.detail
    assert "without native electrical types" in result.detail


def test_dnp_ic_inputs_are_excluded_from_fitted_coverage() -> None:
    observed = ic_supply_netlist().model_copy(update={"dnp_components": ("U40",)})
    requirement = ic_power_input_connectivity_requirement(omit_input_pin="U40.1")

    result = power_connectivity_ic_input_coverage_check(requirement, observed)

    assert result.status == "PASS", result.detail
    assert "1 fitted IC power_in pins" in result.detail


def test_connector_power_inputs_are_outside_the_bounded_ic_scope() -> None:
    observed = ic_supply_netlist()
    observed = observed.model_copy(
        update={
            "pin_electrical_types": {
                **observed.pin_electrical_types,
                "J40.1": "power_in",
            }
        }
    )

    result = power_connectivity_ic_input_coverage_check(
        ic_power_input_connectivity_requirement(), observed
    )

    assert result.status == "PASS", result.detail
    assert "2 fitted IC power_in pins" in result.detail


def test_input_coverage_is_stable_under_native_mapping_order() -> None:
    requirement = ic_power_input_connectivity_requirement()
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

    assert power_connectivity_ic_input_coverage_check(
        requirement, observed
    ) == power_connectivity_ic_input_coverage_check(requirement, reordered)
