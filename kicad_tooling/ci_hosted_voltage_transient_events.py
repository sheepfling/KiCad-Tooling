"""Record source-bound native voltage-transient controls."""

from .ci_hosted_support import HostedLog
from .hwrepo.component_rating_models import (
    ComponentVoltageRatingAnalysis,
    ComponentVoltageRatingRequirement,
)
from .hwrepo.component_voltage_ratings import component_voltage_rating_checks
from .hwrepo.component_voltage_transient_models import ComponentVoltageTransient
from .hwrepo.netlist_contract_models import NetlistContract


def log_voltage_transient_controls(
    observed: NetlistContract,
    log: HostedLog,
    project: str,
    version: str,
    image: str,
    fixture_sha256: str,
    netlist_sha256: str,
) -> None:
    for case, voltage, expected in (("control", 30.0, "PASS"), ("fault", 30.01, "FAIL")):
        requirement = ComponentVoltageRatingRequirement(
            id="transient",
            reference="C1",
            expected_symbol="Device:C",
            expected_footprint="Synthetic:0603",
            expected_part_id="CAP-0603-16V",
            pins=("C1.1", "C1.2"),
            nets=("VLOAD", "GND"),
            rated_working_voltage_v=24,
            maximum_expected_voltage_v=15,
            maximum_utilization_fraction=0.8,
            rating_source="Synthetic working rating",
            rating_conditions="Synthetic conditions",
            stress_basis="Synthetic DC envelope",
            voltage_transient=ComponentVoltageTransient(
                maximum_voltage_v=voltage,
                duration_s=0.01,
                allowable_voltage_v=30,
                rated_duration_s=0.01,
                stress_basis="Synthetic surge envelope",
                rating_basis="Synthetic rated rectangular surge",
            ),
        )
        spec = ComponentVoltageRatingAnalysis(
            basis="Synthetic transient review", requirements=(requirement,)
        )
        checks = component_voltage_rating_checks(spec, observed)
        status = next(check.status for check in checks if check.id.endswith("/transient-voltage"))
        if status != expected or any(
            check.status != "PASS"
            for check in checks
            if not check.id.endswith("/transient-voltage")
        ):
            raise ValueError("Native voltage transient control did not match the expected limit")
        log.event(
            f"component-voltage-rating-fixture/transient-{case}",
            "PASS",
            project=project,
            kicad_version=version,
            image=image,
            fixture_sha256=fixture_sha256,
            normalized_netlist_sha256=netlist_sha256,
            transient_status=status,
        )
