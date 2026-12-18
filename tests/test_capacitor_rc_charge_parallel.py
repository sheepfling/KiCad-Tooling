"""A sustained load can delay or prevent passive capacitor charging."""

import pytest
from pydantic import ValidationError

from kicad_tooling.hwrepo.capacitor_rc_charge_models import CapacitorRcCharge
from tests.test_capacitor_rc_charge import charge_checks, charge_envelope

pytestmark = [pytest.mark.design_lint, pytest.mark.component_lint, pytest.mark.power_lint]


@pytest.mark.parametrize(("load", "status"), ((0, "PASS"), (0.005, "FAIL"), (0.02, "FAIL")))
def test_parallel_load_changes_charge_time(load, status):
    envelope = CapacitorRcCharge.model_validate(
        {
            **charge_envelope().model_dump(),
            "maximum_parallel_load_a": load,
            "parallel_load_basis": "Synthetic constant load",
        }
    )
    rows = {row.id.rsplit("/", 1)[-1]: row for row in charge_checks(envelope)}
    assert rows["rc-charge-time"].status == status
    if load == 0.02:
        assert "unreachable" in rows["rc-charge-time"].detail
        assert rows["rc-charge-time"].observed is None


def test_parallel_load_requires_basis_and_separate_stress():
    base = charge_envelope().model_dump()
    with pytest.raises(ValidationError, match="value and basis"):
        CapacitorRcCharge.model_validate({**base, "maximum_parallel_load_a": 0.001})
    with pytest.raises(ValidationError, match="separate source and resistor stress"):
        CapacitorRcCharge.model_validate(
            {
                **base,
                "maximum_parallel_load_a": 0.001,
                "parallel_load_basis": "Synthetic",
                "source_limits": {
                    "maximum_delivered_charge_c": 1,
                    "charge_basis": "Synthetic",
                },
            }
        )


def test_target_at_loaded_asymptote_is_unreachable():
    envelope = CapacitorRcCharge.model_validate(
        {
            **charge_envelope().model_dump(),
            "maximum_parallel_load_a": 0.01,
            "parallel_load_basis": "Synthetic constant load",
        }
    )
    time = next(row for row in charge_checks(envelope) if row.id.endswith("/rc-charge-time"))
    assert time.status == "FAIL"
    assert time.observed is None
    assert "unreachable" in time.detail
