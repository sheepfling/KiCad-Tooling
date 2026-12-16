"""Bounded RMS ripple loss checks use explicit reviewed ESR and power limits."""

import pytest
from pydantic import ValidationError

from kicad_tooling.hwrepo.component_voltage_ratings import component_voltage_rating_checks
from tests.test_component_ripple_current import ripple_spec
from tests.test_component_voltage_ratings import netlist

pytestmark = [pytest.mark.design_lint, pytest.mark.component_lint, pytest.mark.power_lint]


def loss_spec(allowance: float):
    spec = ripple_spec(1)
    entry = spec.requirements[0].model_dump()
    entry.update(
        ripple_esr_max_ohm=0.1,
        ripple_loss_allowable_w=allowance,
        ripple_loss_basis="Synthetic thermal review at stated frequency",
    )
    return type(spec).model_validate({**spec.model_dump(), "requirements": (entry,)})


@pytest.mark.parametrize("allowance,status", ((0.125, "PASS"), (0.12, "FAIL")))
def test_ripple_loss_limit(allowance, status):
    checks = component_voltage_rating_checks(loss_spec(allowance), netlist())
    assert next(c for c in checks if c.id.endswith("/ripple-current")).status == "PASS"
    assert next(c for c in checks if c.id.endswith("/ripple-loss")).status == status


def test_ripple_loss_requires_native_identity_and_complete_inputs():
    spec = loss_spec(0.125)
    checks = component_voltage_rating_checks(spec, netlist(fault="wrong-part-id"))
    assert next(c for c in checks if c.id.endswith("/ripple-loss")).status == "NOT_APPLICABLE"
    entry = spec.requirements[0]
    with pytest.raises(ValidationError, match="Ripple loss review"):
        type(entry).model_validate({**entry.model_dump(), "ripple_esr_max_ohm": None})
