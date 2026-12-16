"""Record native constant-power hold-up controls."""

from .ci_hosted_support import HostedLog
from .hwrepo.component_charging_models import CapacitorConstantPowerHoldUp
from .hwrepo.component_rating_models import (
    ComponentVoltageRatingAnalysis,
    ComponentVoltageRatingRequirement,
)
from .hwrepo.component_voltage_ratings import component_voltage_rating_checks
from .hwrepo.netlist_contract_models import NetlistContract


def log_constant_power_controls(
    observed: NetlistContract,
    log: HostedLog,
    project: str,
    version: str,
    image: str,
    fixture_sha256: str,
    netlist_sha256: str,
) -> None:
    for case, duration, expected in (("control", 0.0072, "PASS"), ("fault", 0.00721, "FAIL")):
        requirement = ComponentVoltageRatingRequirement(
            id="constant-power",
            reference="C1",
            expected_symbol="Device:C",
            expected_footprint="Synthetic:0603",
            expected_part_id="CAP-0603-16V",
            pins=("C1.1", "C1.2"),
            nets=("VLOAD", "GND"),
            rated_working_voltage_v=24,
            maximum_expected_voltage_v=15,
            maximum_utilization_fraction=0.8,
            rating_source="Synthetic rating",
            rating_conditions="Synthetic conditions",
            stress_basis="Synthetic DC",
            constant_power_hold_up=CapacitorConstantPowerHoldUp(
                minimum_effective_capacitance_f=0.001,
                minimum_initial_voltage_v=10,
                minimum_final_voltage_v=8,
                maximum_load_power_w=2,
                minimum_efficiency=0.8,
                required_duration_s=duration,
                capacitance_basis="Synthetic minimum",
                load_basis="Synthetic power",
                voltage_basis="Synthetic window",
                efficiency_basis="Synthetic efficiency",
            ),
        )
        checks = component_voltage_rating_checks(
            ComponentVoltageRatingAnalysis(
                basis="Synthetic constant-power review", requirements=(requirement,)
            ),
            observed,
        )
        status = next(
            check.status for check in checks if check.id.endswith("/constant-power-hold-up")
        )
        if status != expected:
            raise ValueError("Native constant-power control did not match the expected limit")
        log.event(
            f"component-voltage-rating-fixture/constant-power-{case}",
            "PASS",
            project=project,
            kicad_version=version,
            image=image,
            fixture_sha256=fixture_sha256,
            normalized_netlist_sha256=netlist_sha256,
            constant_power_status=status,
        )
