"""Record native capacitor charging-current controls."""

from .ci_hosted_support import HostedLog
from .hwrepo.component_charging_models import CapacitorChargingEnvelope
from .hwrepo.component_rating_models import (
    ComponentVoltageRatingAnalysis,
    ComponentVoltageRatingRequirement,
)
from .hwrepo.component_voltage_ratings import component_voltage_rating_checks
from .hwrepo.netlist_contract_models import NetlistContract


def log_charging_controls(
    observed: NetlistContract,
    log: HostedLog,
    project: str,
    version: str,
    image: str,
    fixture_sha256: str,
    netlist_sha256: str,
) -> None:
    for case, allowance, expected in (("control", 0.3, "PASS"), ("fault", 0.299, "FAIL")):
        requirement = ComponentVoltageRatingRequirement(
            id="charging",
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
            charging_envelope=CapacitorChargingEnvelope(
                maximum_capacitance_f=0.001,
                voltage_change_v=10,
                minimum_ramp_s=0.1,
                concurrent_load_a=0.2,
                allowable_source_current_a=allowance,
                capacitance_basis="Synthetic maximum",
                ramp_basis="Synthetic linear ramp",
                source_current_basis="Synthetic source budget",
            ),
        )
        checks = component_voltage_rating_checks(
            ComponentVoltageRatingAnalysis(
                basis="Synthetic charging review", requirements=(requirement,)
            ),
            observed,
        )
        status = next(check.status for check in checks if check.id.endswith("/charging-current"))
        if status != expected:
            raise ValueError("Native charging-current control did not match the expected limit")
        log.event(
            f"component-voltage-rating-fixture/charging-{case}",
            "PASS",
            project=project,
            kicad_version=version,
            image=image,
            fixture_sha256=fixture_sha256,
            normalized_netlist_sha256=netlist_sha256,
            charging_status=status,
        )
