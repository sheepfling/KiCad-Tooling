"""Synthetic forward source demand during constant-load charging."""

import pytest
from pydantic import ValidationError

from kicad_tooling.hwrepo.capacitor_rc_charge_models import CapacitorRcCharge
from kicad_tooling.hwrepo.capacitor_rc_loaded_source_models import CapacitorLoadedSourcePeaks
from kicad_tooling.hwrepo.component_voltage_ratings import component_voltage_rating_checks
from tests.test_capacitor_rc_charge import charge_envelope
from tests.test_capacitor_rc_charge_path import charge_resistor
from tests.test_capacitor_rc_charge_source import source_endpoint, source_netlist
from tests.test_component_voltage_ratings import requirement

pytestmark = [pytest.mark.design_lint, pytest.mark.component_lint, pytest.mark.power_lint]


def source_charge(load: float) -> CapacitorRcCharge:
    return CapacitorRcCharge.model_validate(
        {
            **charge_envelope().model_dump(),
            "resistor": charge_resistor(),
            "source_endpoint": source_endpoint(),
            "maximum_parallel_load_a": load,
            "parallel_load_basis": "Synthetic constant load",
            "loaded_source_peaks": {
                "maximum_forward_current_a": 0.12,
                "current_basis": "Synthetic current",
                "maximum_forward_power_w": 1.44,
                "power_basis": "Synthetic power",
            },
        }
    )


def source_rows(charge: CapacitorRcCharge, *, mismatch: bool = False):
    spec = requirement()
    entry = spec.requirements[0].model_copy(update={"rc_charge": charge})
    observed = source_netlist()
    if mismatch:
        observed = observed.model_copy(update={"dnp_components": ("J1",)})
    checks = component_voltage_rating_checks(
        spec.model_copy(update={"requirements": (entry,)}), observed
    )
    return {c.id.rsplit("/", 1)[-1]: c for c in checks if "/rc-loaded-source-" in c.id}


@pytest.mark.parametrize(
    ("load", "status", "current"), [(0.05, "PASS", 0.12), (0.13, "FAIL", 0.13)]
)
def test_forward_source_peak_includes_sustained_load(load: float, status: str, current: float):
    rows = source_rows(source_charge(load))
    assert all(row.status == status for row in rows.values())
    assert rows["rc-loaded-source-forward-current"].observed == pytest.approx(current)
    assert rows["rc-loaded-source-forward-power"].observed == pytest.approx(12 * current)


def test_source_mismatch_suppresses_peak_comparison():
    assert all(
        row.status == "NOT_APPLICABLE"
        for row in source_rows(source_charge(0.05), mismatch=True).values()
    )


def test_source_peak_contract_requires_mapped_source_and_load():
    data = source_charge(0.05).model_dump()
    for field in ("source_endpoint", "maximum_parallel_load_a"):
        with pytest.raises(ValidationError):
            CapacitorRcCharge.model_validate({**data, field: None})
    with pytest.raises(ValidationError, match="reviewed basis"):
        CapacitorLoadedSourcePeaks(
            maximum_forward_current_a=1, current_basis="Synthetic", maximum_forward_power_w=1
        )
