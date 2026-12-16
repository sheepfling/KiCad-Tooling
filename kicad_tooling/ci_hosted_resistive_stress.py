"""Native synthetic resistive-stress consistency controls."""

from .ci_hosted_support import HostedLog
from .hwrepo.component_power_ratings import component_power_rating_checks
from .hwrepo.component_rating_models import (
    ComponentPowerRatingAnalysis,
    ComponentPowerRatingRequirement,
)
from .hwrepo.component_resistive_stress_models import ComponentResistiveStress
from .hwrepo.netlist_contract_models import NetlistContract


def log_resistive_stress_controls(
    observed: NetlistContract,
    log: HostedLog,
    project: str,
    version: str,
    image: str,
    fixture_sha256: str,
    netlist_sha256: str,
) -> None:
    for case, power, expected in (("control", 0.1, "PASS"), ("fault", 0.099, "FAIL")):
        requirement = ComponentPowerRatingRequirement(
            id="resistive-control",
            reference="R1",
            expected_symbol="Device:R",
            expected_footprint="Synthetic:R_0603",
            expected_part_id="RES-SYNTHETIC-0603",
            pins=("R1.1", "R1.2"),
            nets=("INPUT", "OUTPUT"),
            rated_power_w=0.5,
            derated_allowable_power_w=0.25,
            maximum_expected_power_w=power,
            maximum_utilization_fraction=0.8,
            rating_source="Synthetic power table",
            rating_conditions="Synthetic board conditions",
            derating_basis="Synthetic curve",
            stress_basis="Synthetic power envelope",
            resistive_stress=ComponentResistiveStress(
                maximum_current_a_rms=0.2,
                maximum_resistance_ohm=2.5,
                current_basis="Synthetic RMS bound",
                resistance_basis="Synthetic tolerance bound",
            ),
        )
        checks = component_power_rating_checks(
            ComponentPowerRatingAnalysis(
                basis="Synthetic stress review", requirements=(requirement,)
            ),
            observed,
        )
        result = next(c for c in checks if c.id.endswith("/resistive-stress"))
        if result.status != expected or any(c.status != "PASS" for c in checks if c != result):
            raise ValueError("Native resistive stress did not distinguish the reviewed envelope")
        log.event(
            f"component-power-rating-fixture/resistive-{case}",
            "PASS",
            project=project,
            kicad_version=version,
            image=image,
            fixture_sha256=fixture_sha256,
            normalized_netlist_sha256=netlist_sha256,
            resistive_status=result.status,
            declared_power_w=power,
        )
