"""Synthetic DC balancing identity, topology and resistance controls."""

import pytest
from pydantic import ValidationError

from kicad_tooling.hwrepo.capacitor_series_models import SeriesCapacitorBalanceResistor
from kicad_tooling.hwrepo.component_voltage_ratings import component_voltage_rating_checks
from tests.test_capacitor_series_sharing import series_netlist, series_spec

pytestmark = [pytest.mark.design_lint, pytest.mark.component_lint, pytest.mark.power_lint]


def balanced_stack(voltage=24.0):
    spec = series_spec(voltage)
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
def test_dc_resistor_tolerance_bounds(voltage, status):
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
