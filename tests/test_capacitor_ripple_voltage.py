"""Check signed capacitor ripple excursions against declared stress."""

import pytest
from pydantic import ValidationError

from kicad_tooling.hwrepo.capacitor_ripple_voltage_models import CapacitorRippleVoltageEnvelope
from kicad_tooling.hwrepo.component_voltage_ratings import component_voltage_rating_checks
from tests.test_capacitor_ripple_thermal import thermal_spec
from tests.test_component_voltage_ratings import netlist

pytestmark = [pytest.mark.design_lint, pytest.mark.component_lint, pytest.mark.power_lint]


def voltage_spec(positive: float, negative: float):
    spec = thermal_spec(75)
    entry = spec.requirements[0].model_dump()
    entry.update(
        maximum_expected_voltage_v=5,
        maximum_expected_reverse_voltage_v=1,
        allowable_reverse_voltage_v=1,
        reverse_voltage_basis="Synthetic rating",
    )
    entry["ripple_spectrum"]["voltage_envelope"] = CapacitorRippleVoltageEnvelope(
        minimum_dc_voltage_v=0,
        maximum_dc_voltage_v=4,
        maximum_positive_excursion_v=positive,
        maximum_negative_excursion_v=negative,
        bias_basis="Synthetic bias",
        excursion_basis="Synthetic peaks",
    ).model_dump()
    return type(spec).model_validate({**spec.model_dump(), "requirements": (entry,)})


@pytest.mark.parametrize(
    ("positive", "negative", "forward", "reverse"),
    [
        (1, 1, "PASS", "PASS"),
        (1.01, 1, "FAIL", "PASS"),
        (1, 1.01, "PASS", "FAIL"),
    ],
)
def test_signed_ripple_envelope(
    positive: float, negative: float, forward: str, reverse: str
) -> None:
    spec = voltage_spec(positive, negative)
    checks = component_voltage_rating_checks(spec, netlist())
    assert next(c for c in checks if c.id.endswith("/ripple-forward-envelope")).status == forward
    assert next(c for c in checks if c.id.endswith("/ripple-reverse-envelope")).status == reverse
    missing = component_voltage_rating_checks(spec, netlist(fault="wrong-part-id"))
    assert all(
        c.status == "NOT_APPLICABLE"
        for c in missing
        if "/ripple-" in c.id and c.id.endswith("-envelope")
    )


def test_bias_bounds_ordered() -> None:
    with pytest.raises(ValidationError, match="bounds must be ordered"):
        CapacitorRippleVoltageEnvelope(
            minimum_dc_voltage_v=2,
            maximum_dc_voltage_v=1,
            maximum_positive_excursion_v=0,
            maximum_negative_excursion_v=0,
            bias_basis="Synthetic",
            excursion_basis="Synthetic",
        )
