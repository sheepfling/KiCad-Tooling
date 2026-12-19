"""Native rectangular pulse controls on the synthetic resistor fixture."""

from .ci_hosted_support import HostedLog
from .hwrepo.component_power_ratings import component_power_rating_checks
from .hwrepo.component_pulse_models import ComponentPulseBudget
from .hwrepo.component_rating_models import (
    ComponentPowerRatingAnalysis,
    ComponentPowerRatingRequirement,
)
from .hwrepo.netlist_contract_models import NetlistContract


def log_pulse_controls(
    observed: NetlistContract,
    log: HostedLog,
    project: str,
    version: str,
    image: str,
    fixture_sha256: str,
    netlist_sha256: str,
) -> None:
    for case, duration, expected in (("control", 0.01, "PASS"), ("fault", 0.011, "FAIL")):
        requirement = ComponentPowerRatingRequirement(
            id="pulse-control",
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
            stress_basis="Synthetic power envelope",
            pulse_budget=ComponentPulseBudget(
                maximum_pulse_power_w=8,
                maximum_pulse_duration_s=duration,
                rated_pulse_duration_s=0.01,
                allowable_pulse_power_w=10,
                allowable_pulse_energy_j=0.1,
                rating_basis="Synthetic rectangular pulse rating",
                pulse_basis="Synthetic isolated rectangular pulse",
            ),
        )
        checks = component_power_rating_checks(
            ComponentPowerRatingAnalysis(
                basis="Synthetic pulse review", requirements=(requirement,)
            ),
            observed,
        )
        result = next(c for c in checks if c.id.endswith("/pulse-duration"))
        if (
            result.status != expected
            or any(c.status != "PASS" for c in checks if "/pulse-" not in c.id)
            or any(
                c.status != ("PASS" if expected == "PASS" else "NOT_APPLICABLE")
                for c in checks
                if c.id.endswith(("/pulse-power", "/pulse-energy"))
            )
        ):
            raise ValueError("Native pulse controls did not distinguish the reviewed duration")
        log.event(
            f"component-power-rating-fixture/pulse-{case}",
            "PASS",
            project=project,
            kicad_version=version,
            image=image,
            fixture_sha256=fixture_sha256,
            normalized_netlist_sha256=netlist_sha256,
            pulse_duration_status=result.status,
        )


def log_pulse_average_controls(
    observed: NetlistContract,
    log: HostedLog,
    project: str,
    version: str,
    image: str,
    fixture_sha256: str,
    netlist_sha256: str,
) -> None:
    for case, period, expected in (("control", 0.8, "PASS"), ("fault", 0.79, "FAIL")):
        requirement = ComponentPowerRatingRequirement(
            id="average-control",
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
            stress_basis="Synthetic power envelope",
            pulse_budget=ComponentPulseBudget(
                maximum_pulse_power_w=8,
                maximum_pulse_duration_s=0.01,
                rated_pulse_duration_s=0.01,
                allowable_pulse_power_w=10,
                allowable_pulse_energy_j=0.1,
                rating_basis="Synthetic rectangular rating",
                pulse_basis="Synthetic rectangular pulse",
                rated_minimum_repetition_period_s=0.5,
                minimum_repetition_period_s=period,
                repetition_basis="Synthetic minimum period",
            ),
        )
        checks = component_power_rating_checks(
            ComponentPowerRatingAnalysis(
                basis="Synthetic average review", requirements=(requirement,)
            ),
            observed,
        )
        result = next(c for c in checks if c.id.endswith("/pulse-average"))
        if result.status != expected or any(c.status != "PASS" for c in checks if c != result):
            raise ValueError("Native pulse average did not distinguish the expected envelope")
        log.event(
            f"component-power-rating-fixture/average-{case}",
            "PASS",
            project=project,
            kicad_version=version,
            image=image,
            fixture_sha256=fixture_sha256,
            normalized_netlist_sha256=netlist_sha256,
            average_status=result.status,
        )
