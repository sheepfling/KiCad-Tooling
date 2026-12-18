"""Unmodeled ripple frequencies invalidate aggregate current and loss bounds."""

import pytest

from kicad_tooling.hwrepo.component_voltage_ratings import component_voltage_rating_checks
from tests.test_capacitor_ripple_spectrum import _current_spectrum_spec
from tests.test_component_voltage_ratings import netlist

pytestmark = [pytest.mark.design_lint, pytest.mark.component_lint, pytest.mark.power_lint]


@pytest.mark.parametrize(("frequency", "status"), ((100, "PASS"), (500, "NOT_APPLICABLE")))
def test_aggregate_checks_require_frequency_coverage(frequency, status):
    spec = _current_spectrum_spec(3)
    entry = spec.requirements[0].model_dump()
    entry["ripple_spectrum"].update(
        required_frequency_hz=(frequency,), frequency_inventory_basis="Synthetic inventory"
    )
    spec = type(spec).model_validate({**spec.model_dump(), "requirements": (entry,)})
    checks = component_voltage_rating_checks(spec, netlist())
    for suffix in ("ripple-spectrum-loss", "ripple-spectrum-current"):
        assert next(c for c in checks if c.id.endswith("/" + suffix)).status == status
    assert next(c for c in checks if c.id.endswith("/ripple-frequency-coverage")).status == (
        "PASS" if frequency == 100 else "FAIL"
    )
