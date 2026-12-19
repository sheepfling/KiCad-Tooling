"""Synthetic peak resistor stress under a constant parallel load."""

import pytest
from pydantic import ValidationError

from kicad_tooling.hwrepo.capacitor_rc_charge_models import CapacitorRcCharge
from kicad_tooling.hwrepo.capacitor_rc_loaded_stress_models import CapacitorLoadedChargeStress
from kicad_tooling.hwrepo.component_voltage_ratings import component_voltage_rating_checks
from kicad_tooling.hwrepo.netlist_contract_models import NetlistContract
from tests.test_capacitor_rc_charge import charge_envelope
from tests.test_capacitor_rc_charge_path import charge_path_netlist, charge_resistor
from tests.test_component_voltage_ratings import requirement

pytestmark = [pytest.mark.design_lint, pytest.mark.component_lint, pytest.mark.power_lint]


def loaded_charge(**updates: object) -> CapacitorRcCharge:
    return CapacitorRcCharge.model_validate(
        {
            **charge_envelope().model_dump(),
            "resistor": charge_resistor(),
            "maximum_initial_voltage_v": 14,
            "initial_voltage_basis": "Synthetic precharge bound",
            "maximum_parallel_load_a": 0.1,
            "parallel_load_basis": "Synthetic constant current sink",
            "loaded_stress": {
                "maximum_peak_power_w": 2,
                "power_basis": "Synthetic continuous power allowance",
                "maximum_peak_current_a": 0.12,
                "current_basis": "Synthetic current allowance",
                "maximum_peak_voltage_v": 20,
                "voltage_basis": "Synthetic voltage allowance",
            },
            **updates,
        }
    )


def stress_rows(charge: CapacitorRcCharge, observed: NetlistContract | None = None):
    spec = requirement()
    entry = spec.requirements[0].model_copy(update={"rc_charge": charge})
    checks = component_voltage_rating_checks(
        spec.model_copy(update={"requirements": (entry,)}), observed or charge_path_netlist()
    )
    return {c.id.rsplit("/", 1)[-1]: c for c in checks if "/rc-loaded-charge-" in c.id}


@pytest.mark.parametrize(
    ("load", "power", "current", "voltage"),
    [
        (0.1, 2, 0.12, 20),
        (0.05, 1.44, 0.12, 12),
    ],
)
def test_peak_bounds_include_initial_and_sustained_endpoints(
    load: float, power: float, current: float, voltage: float
):
    stress = CapacitorLoadedChargeStress(
        maximum_peak_power_w=power,
        power_basis="Synthetic power",
        maximum_peak_current_a=current,
        current_basis="Synthetic current",
        maximum_peak_voltage_v=voltage,
        voltage_basis="Synthetic voltage",
    )
    rows = stress_rows(loaded_charge(maximum_parallel_load_a=load, loaded_stress=stress))
    assert all(row.status == "PASS" for row in rows.values())
    assert rows["rc-loaded-charge-peak-power"].observed == pytest.approx(power)
    assert rows["rc-loaded-charge-peak-current"].observed == pytest.approx(0.12)
    assert rows["rc-loaded-charge-peak-voltage"].observed == pytest.approx(voltage)


def test_peak_limit_failure_and_native_path_mismatch():
    charge = loaded_charge(maximum_parallel_load_a=0.11)
    rows = stress_rows(charge)
    assert rows["rc-loaded-charge-peak-power"].status == "FAIL"
    assert rows["rc-loaded-charge-peak-voltage"].status == "FAIL"
    assert rows["rc-loaded-charge-peak-current"].status == "PASS"
    observed = charge_path_netlist().model_copy(update={"dnp_components": ("R1",)})
    assert all(row.status == "NOT_APPLICABLE" for row in stress_rows(charge, observed).values())


@pytest.mark.parametrize(
    "missing", ["maximum_parallel_load_a", "resistor", "maximum_initial_voltage_v"]
)
def test_loaded_stress_requires_scoped_evidence(missing: str):
    data = loaded_charge().model_dump()
    data[missing] = None
    with pytest.raises(ValidationError):
        CapacitorRcCharge.model_validate(data)


def test_loaded_stress_requires_optional_limit_bases():
    with pytest.raises(ValidationError, match="reviewed basis"):
        CapacitorLoadedChargeStress(
            maximum_peak_power_w=1, power_basis="Synthetic", maximum_peak_current_a=1
        )
