"""Synthetic DC balancing identity, topology and resistance controls."""

import pytest
from pydantic import ValidationError

from kicad_tooling.hwrepo.capacitor_series_models import (
    SeriesCapacitorBalanceResistor,
    SeriesCapacitorLeakageScreen,
)
from kicad_tooling.hwrepo.component_voltage_ratings import component_voltage_rating_checks
from tests.test_capacitor_series_sharing import series_netlist, series_spec

pytestmark = [pytest.mark.design_lint, pytest.mark.component_lint, pytest.mark.power_lint]


def balanced_stack(voltage: float = 24.0):
    spec = series_spec(voltage)
    spec = spec.model_copy(
        update={
            "requirements": tuple(
                item.model_copy(update={"maximum_expected_voltage_v": round(voltage * 2 / 3, 10)})
                for item in spec.requirements
            )
        }
    )
    resistors = tuple(
        SeriesCapacitorBalanceResistor(
            requirement_id=member,
            reference=ref,
            expected_symbol="Device:R",
            expected_footprint="Synthetic:R",
            expected_part_id="RES-SYNTHETIC",
            pins=(f"{ref}.1", f"{ref}.2"),
            nets=nets,
            minimum_ohms=minimum,
            maximum_ohms=maximum,
            basis="Synthetic tolerance",
            negligible_leakage_basis="Synthetic reviewed negligible leakage",
        )
        for member, ref, nets, minimum, maximum in (
            ("upper", "R1", ("VINPUT", "MID"), 100, 200),
            ("lower", "R2", ("MID", "GND"), 100, 100),
        )
    )
    group = spec.series_sharing[0].model_copy(update={"dc_balancing": resistors})
    spec = type(spec).model_validate({**spec.model_dump(), "series_sharing": (group,)})
    source = series_netlist()
    part = source.components["C1"].model_copy(
        update={"footprint": "Synthetic:R", "part_id": "RES-SYNTHETIC"}
    )
    observed = source.model_copy(
        update={
            "components": {**source.components, "R1": part, "R2": part},
            "component_symbols": {**source.component_symbols, "R1": "Device:R", "R2": "Device:R"},
            "component_pin_numbers": {
                **source.component_pin_numbers,
                "R1": ("1", "2"),
                "R2": ("1", "2"),
            },
            "nets": {
                "VINPUT": ("C1.1", "R1.1"),
                "MID": ("C1.2", "C2.1", "R1.2", "R2.1"),
                "GND": ("C2.2", "R2.2"),
            },
        }
    )
    return spec, observed


@pytest.mark.parametrize(("voltage", "status"), ((19.2, "PASS"), (24, "FAIL")))
def test_dc_resistor_tolerance_bounds(voltage: float, status: str):
    spec, observed = balanced_stack(voltage)
    checks = {c.id: c for c in component_voltage_rating_checks(spec, observed)}
    assert checks["capacitor-series/stack/topology"].status == "PASS"
    upper = checks["capacitor-series/stack/upper/dc-voltage"]
    assert upper.status == status
    assert upper.observed == pytest.approx(voltage * 2 / 3)


def test_missing_or_changed_balance_resistor_blocks_topology():
    spec, observed = balanced_stack()
    observed = observed.model_copy(update={"dnp_components": ("R1",)})
    checks = {c.id: c for c in component_voltage_rating_checks(spec, observed)}
    assert checks["capacitor-series/stack/topology"].status == "FAIL"
    assert checks["capacitor-series/stack/upper/dc-voltage"].status == "NOT_APPLICABLE"
    group = spec.series_sharing[0]
    with pytest.raises(ValidationError, match="one resistor per"):
        type(group).model_validate({**group.model_dump(), "dc_balancing": group.dc_balancing[:1]})


def balanced_power_stack(allowance: float):
    spec, observed = balanced_stack(24)
    group = spec.series_sharing[0]
    resistor = group.dc_balancing[0].model_copy(
        update={
            "allowable_power_w": allowance,
            "maximum_power_utilization": 1,
            "power_rating_basis": "Synthetic derated power",
        }
    )
    group = group.model_copy(update={"dc_balancing": (resistor, group.dc_balancing[1])})
    requirements = tuple(
        item.model_copy(update={"rated_working_voltage_v": 24}) for item in spec.requirements
    )
    return spec.model_copy(
        update={"series_sharing": (group,), "requirements": requirements}
    ), observed


@pytest.mark.parametrize(("allowance", "expected"), ((1.44, "PASS"), (1.43, "FAIL")))
def test_balance_power_uses_worst_case_resistance(allowance: float, expected: str):
    spec, observed = balanced_power_stack(allowance)
    checks = component_voltage_rating_checks(spec, observed)
    check = next(c for c in checks if c.id.endswith("/upper/balance-power"))
    assert check.status == expected
    assert check.observed == pytest.approx(1.44)


def test_balance_power_requires_complete_rating():
    spec, _ = balanced_stack()
    resistor = spec.series_sharing[0].dc_balancing[0]
    with pytest.raises(ValidationError, match="Balancing power requires"):
        type(resistor).model_validate({**resistor.model_dump(), "allowable_power_w": 1})


def balanced_voltage_stack(allowance: float):
    spec, observed = balanced_stack(24)
    group = spec.series_sharing[0]
    upper = group.dc_balancing[0].model_copy(
        update={
            "allowable_voltage_v": allowance,
            "maximum_voltage_utilization": 0.8,
            "voltage_rating_basis": "Synthetic working voltage",
        }
    )
    group = group.model_copy(update={"dc_balancing": (upper, group.dc_balancing[1])})
    requirements = tuple(
        item.model_copy(update={"rated_working_voltage_v": 24}) for item in spec.requirements
    )
    return spec.model_copy(
        update={"series_sharing": (group,), "requirements": requirements}
    ), observed


@pytest.mark.parametrize(("allowance", "expected"), ((20, "PASS"), (19, "FAIL")))
def test_balance_voltage_uses_worst_case_resistance(allowance: float, expected: str):
    spec, observed = balanced_voltage_stack(allowance)
    check = next(
        c
        for c in component_voltage_rating_checks(spec, observed)
        if c.id == "capacitor-series/stack/upper/balance-voltage"
    )
    assert check.status == expected
    assert check.observed == pytest.approx(16)


def test_balance_voltage_requires_complete_rating():
    spec, _ = balanced_stack()
    resistor = spec.series_sharing[0].dc_balancing[0]
    with pytest.raises(ValidationError, match="Balancing voltage requires"):
        type(resistor).model_validate({**resistor.model_dump(), "allowable_voltage_v": 20})


def leakage_screen_stack(leakage: float):
    spec, observed = balanced_stack(24)
    group = spec.series_sharing[0].model_copy(
        update={
            "leakage_screen": SeriesCapacitorLeakageScreen(
                minimum_stack_voltage_v=12,
                maximum_total_leakage_a=leakage,
                maximum_leakage_fraction=0.01,
                basis="Synthetic leakage bound",
            )
        }
    )
    requirements = tuple(
        item.model_copy(update={"rated_working_voltage_v": 24, "maximum_expected_voltage_v": 16.08})
        for item in spec.requirements
    )
    return spec.model_copy(
        update={"series_sharing": (group,), "requirements": requirements}
    ), observed


@pytest.mark.parametrize(("leakage", "expected"), ((0.0004, "PASS"), (0.0005, "FAIL")))
def test_leakage_screen_uses_minimum_divider_current(leakage: float, expected: str):
    spec, observed = leakage_screen_stack(leakage)
    checks = {c.id: c for c in component_voltage_rating_checks(spec, observed)}
    assert checks["capacitor-series/stack/leakage-screen"].status == expected
    assert checks["capacitor-series/stack/upper/dc-voltage"].status == (
        "PASS" if expected == "PASS" else "NOT_APPLICABLE"
    )


@pytest.mark.parametrize(("rating", "expected"), ((20.1, "PASS"), (20, "FAIL")))
def test_leakage_adjusted_voltage_includes_conservative_margin(rating: float, expected: str):
    spec, observed = leakage_screen_stack(0.0004)
    requirements = tuple(
        item.model_copy(update={"rated_working_voltage_v": rating}) for item in spec.requirements
    )
    checks = {
        c.id: c
        for c in component_voltage_rating_checks(
            spec.model_copy(update={"requirements": requirements}), observed
        )
    }
    check = checks["capacitor-series/stack/upper/leakage-adjusted-voltage"]
    assert check.status == expected
    assert check.observed == pytest.approx(16.08)


def leakage_power_stack(allowance: float):
    spec, observed = leakage_screen_stack(0.0004)
    group = spec.series_sharing[0]
    upper = group.dc_balancing[0].model_copy(
        update={
            "allowable_power_w": allowance,
            "maximum_power_utilization": 1,
            "power_rating_basis": "Synthetic power rating",
        }
    )
    group = group.model_copy(update={"dc_balancing": (upper, group.dc_balancing[1])})
    return spec.model_copy(update={"series_sharing": (group,)}), observed


@pytest.mark.parametrize(("allowance", "expected"), ((2.586, "PASS"), (2.58, "FAIL")))
def test_leakage_adjusted_power_uses_voltage_and_resistance_bounds(allowance: float, expected: str):
    spec, observed = leakage_power_stack(allowance)
    checks = component_voltage_rating_checks(spec, observed)
    check = next(c for c in checks if c.id == "capacitor-series/stack/upper/leakage-adjusted-power")
    assert check.status == expected
    assert check.observed == pytest.approx(16.08**2 / 100)


def leakage_voltage_stack(allowance: float):
    spec, observed = leakage_screen_stack(0.0004)
    group = spec.series_sharing[0]
    upper = group.dc_balancing[0].model_copy(
        update={
            "allowable_voltage_v": allowance,
            "maximum_voltage_utilization": 1,
            "voltage_rating_basis": "Synthetic voltage rating",
        }
    )
    group = group.model_copy(update={"dc_balancing": (upper, group.dc_balancing[1])})
    return spec.model_copy(update={"series_sharing": (group,)}), observed


@pytest.mark.parametrize(("allowance", "expected"), ((16.08, "PASS"), (16.07, "FAIL")))
def test_leakage_adjusted_resistor_voltage(allowance: float, expected: str):
    spec, observed = leakage_voltage_stack(allowance)
    check = next(
        c
        for c in component_voltage_rating_checks(spec, observed)
        if c.id == "capacitor-series/stack/upper/leakage-adjusted-resistor-voltage"
    )
    assert check.status == expected
    assert check.observed == pytest.approx(16.08)


def short_resistor_stack(allowance: float):
    spec, observed = balanced_stack(24)
    group = spec.series_sharing[0]
    upper = group.dc_balancing[0].model_copy(
        update={
            "allowable_voltage_v": allowance,
            "maximum_voltage_utilization": 1,
            "voltage_rating_basis": "Synthetic voltage rating",
            "allowable_power_w": 5.76,
            "maximum_power_utilization": 1,
            "power_rating_basis": "Synthetic power rating",
        }
    )
    group = group.model_copy(
        update={
            "single_short_fault_basis": "Synthetic short",
            "dc_balancing": (upper, group.dc_balancing[1]),
        }
    )
    requirements = tuple(
        item.model_copy(update={"rated_working_voltage_v": 40, "maximum_expected_voltage_v": 24})
        for item in spec.requirements
    )
    return spec.model_copy(
        update={"series_sharing": (group,), "requirements": requirements}
    ), observed


@pytest.mark.parametrize(("allowance", "expected"), ((24, "PASS"), (23, "FAIL")))
def test_single_short_resistor_stress(allowance: float, expected: str):
    spec, observed = short_resistor_stack(allowance)
    checks = {c.id: c for c in component_voltage_rating_checks(spec, observed)}
    assert checks["capacitor-series/stack/upper/single-short-resistor-voltage"].status == expected
    power = checks["capacitor-series/stack/upper/single-short-resistor-power"]
    assert power.status == "PASS"
    assert power.observed == pytest.approx(5.76)
