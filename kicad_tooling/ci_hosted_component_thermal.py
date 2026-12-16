"""Exercise reviewed thermal bounds against the native resistor fixture."""

from .ci_hosted_support import HostedLog
from .hwrepo.component_power_ratings import component_power_rating_checks
from .hwrepo.component_rating_models import (
    ComponentPowerRatingAnalysis,
    ComponentPowerRatingRequirement,
)
from .hwrepo.component_thermal_models import ComponentThermalBudget
from .hwrepo.netlist_contract_models import NetlistContract


def log_thermal_controls(
    observed: NetlistContract,
    log: HostedLog,
    project: str,
    version: str,
    image: str,
    fixture_sha256: str,
    netlist_sha256: str,
) -> None:
    for case, limit, expected in (("control", 60, "PASS"), ("fault", 59.99, "FAIL")):
        requirement = ComponentPowerRatingRequirement(
            id="thermal-control",
            reference="R1",
            expected_symbol="Device:R",
            expected_footprint="Synthetic:R_0603",
            expected_part_id="RES-SYNTHETIC-0603",
            pins=("R1.1", "R1.2"),
            nets=("INPUT", "OUTPUT"),
            rated_power_w=0.5,
            derated_allowable_power_w=0.25,
            maximum_expected_power_w=0.1,
            maximum_utilization_fraction=0.8,
            rating_source="Synthetic power table",
            rating_conditions="Synthetic board conditions",
            derating_basis="Synthetic curve",
            stress_basis="Synthetic dissipation envelope",
            thermal_budget=ComponentThermalBudget(
                maximum_ambient_c=50,
                maximum_component_c=limit,
                thermal_resistance_c_per_w=100,
                thermal_model_basis="Synthetic mounted steady-state model",
            ),
        )
        checks = component_power_rating_checks(
            ComponentPowerRatingAnalysis(
                basis="Synthetic thermal review", requirements=(requirement,)
            ),
            observed,
        )
        result = next(c for c in checks if c.id.endswith("/thermal-budget"))
        if result.status != expected or any(c.status != "PASS" for c in checks if c != result):
            raise ValueError("Native thermal control did not match the reviewed limit")
        log.event(
            f"component-power-rating-fixture/thermal-{case}",
            "PASS",
            project=project,
            kicad_version=version,
            image=image,
            fixture_sha256=fixture_sha256,
            normalized_netlist_sha256=netlist_sha256,
            thermal_status=result.status,
            component_limit_c=limit,
        )
