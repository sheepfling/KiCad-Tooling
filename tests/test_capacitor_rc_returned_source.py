"""Check precharged capacitor energy returned to a bounded voltage source."""

import pytest
from pydantic import ValidationError

from kicad_tooling.hwrepo.capacitor_rc_charge_models import CapacitorRcCharge
from kicad_tooling.hwrepo.capacitor_rc_source_limits import CapacitorChargeSourceLimits
from tests.test_capacitor_rc_charge import charge_checks, charge_envelope

pytestmark = [pytest.mark.design_lint, pytest.mark.component_lint, pytest.mark.power_lint]


@pytest.mark.parametrize(("limit", "expected"), ((0.121, "PASS"), (0.120, "FAIL")))
def test_returned_energy_and_power_use_interior_source_peak(limit: float, expected: str) -> None:
    limits = CapacitorChargeSourceLimits(
        maximum_returned_charge_c=0.012,
        returned_charge_basis="Synthetic charge acceptance",
        maximum_returned_energy_j=limit,
        returned_energy_basis="Synthetic energy acceptance",
        maximum_returned_peak_power_w=limit * 10,
        returned_power_basis="Synthetic peak acceptance",
    )
    charge = CapacitorRcCharge.model_validate(
        {
            **charge_envelope().model_dump(),
            "maximum_initial_voltage_v": 22,
            "initial_voltage_basis": "Synthetic precharge",
            "source_limits": limits,
        }
    )
    rows = {row.id.rsplit("/", 1)[-1]: row for row in charge_checks(charge)}
    assert rows["rc-source-returned-charge"].observed == pytest.approx(0.012)
    assert rows["rc-source-returned-charge"].status == "PASS"
    assert rows["rc-source-returned-energy"].observed == pytest.approx(0.121)
    assert rows["rc-source-returned-power"].observed == pytest.approx(1.21)
    assert rows["rc-source-returned-energy"].status == expected
    assert rows["rc-source-returned-power"].status == expected
    unavailable = charge_checks(charge, fault="wrong-part-id")
    assert all(
        row.status == "NOT_APPLICABLE" for row in unavailable if "/rc-source-returned-" in row.id
    )


def test_returned_source_limits_require_precharge_and_bases() -> None:
    with pytest.raises(ValidationError, match="matching reviewed bases"):
        CapacitorChargeSourceLimits(maximum_returned_energy_j=1)
    limits = CapacitorChargeSourceLimits(
        maximum_returned_energy_j=1, returned_energy_basis="Synthetic"
    )
    with pytest.raises(ValidationError, match="maximum initial voltage"):
        CapacitorRcCharge.model_validate(
            {**charge_envelope().model_dump(), "source_limits": limits}
        )


@pytest.mark.parametrize(
    ("initial", "expected_energy", "expected_charge"),
    ((8, 0, 0), (21, 0.11025, 0.011), (30, 0.216, 0.020)),
)
def test_returned_source_extrema_at_interval_endpoints(
    initial: float, expected_energy: float, expected_charge: float
) -> None:
    charge = CapacitorRcCharge.model_validate(
        {
            **charge_envelope().model_dump(),
            "maximum_initial_voltage_v": initial,
            "initial_voltage_basis": "Synthetic precharge",
            "source_limits": {
                "maximum_returned_energy_j": 1,
                "returned_energy_basis": "Synthetic energy",
                "maximum_returned_charge_c": 1,
                "returned_charge_basis": "Synthetic charge",
            },
        }
    )
    rows = {row.id.rsplit("/", 1)[-1]: row for row in charge_checks(charge)}
    assert rows["rc-source-returned-energy"].observed == pytest.approx(expected_energy)
    assert rows["rc-source-returned-charge"].observed == pytest.approx(expected_charge)
