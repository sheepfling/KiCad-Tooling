"""Verify fuse coordination limits using a repeated native fuse export."""

from .ci_hosted_component_rating_context import ComponentRatingFixtureContext
from .ci_hosted_support import HostedLog
from .hwrepo.component_power_ratings import component_power_rating_checks
from .hwrepo.component_rating_models import (
    ComponentPowerRatingAnalysis,
    ComponentPowerRatingRequirement,
)
from .hwrepo.evidence import digest
from .hwrepo.fuse_clearing_models import FuseClearingCoordination
from .hwrepo.fuse_clearing_time_models import FuseClearingTime
from .hwrepo.fuse_interrupting_models import FuseInterruptingRating
from .hwrepo.fuse_startup_models import FuseStartupPulse
from .hwrepo.native_report_parsing import read_netlist


def verify_fuse_coordination_fixture(
    context: ComponentRatingFixtureContext, log: HostedLog
) -> None:
    observed = read_netlist(context.output / "fuse.first.netlist.xml")
    if observed != read_netlist(context.output / "fuse.repeat.netlist.xml"):
        raise ValueError("Native fuse exports differ")
    for case, bound, expected in (("control", 10, "PASS"), ("fault", 11, "FAIL")):
        rating = FuseInterruptingRating(
            circuit_kind="DC",
            rated_circuit_kind="DC",
            maximum_circuit_voltage_v=24,
            rated_interrupting_voltage_v=32,
            prospective_fault_current_a=500,
            rated_interrupting_current_a=500,
            fault_basis="Synthetic fault",
            rating_basis="Synthetic rating",
            conditions_basis="Synthetic DC conditions",
            clearing=FuseClearingCoordination(
                minimum_fault_current_a=100,
                maximum_fault_current_a=500,
                clearing_bound_minimum_current_a=100,
                clearing_bound_maximum_current_a=500,
                maximum_total_clearing_a2s=bound,
                minimum_withstand_a2s=10,
                fault_basis="Synthetic fault range",
                clearing_basis="Synthetic total clearing",
                withstand_basis="Synthetic withstand",
            ),
            clearing_time=FuseClearingTime(
                minimum_fault_current_a=100,
                maximum_fault_current_a=500,
                curve_minimum_current_a=100,
                curve_maximum_current_a=500,
                maximum_total_clearing_time_s=bound,
                allowable_fault_duration_s=10,
                fault_basis="Synthetic fault range",
                curve_basis="Synthetic time curve",
                withstand_basis="Synthetic time withstand",
            ),
            startup=FuseStartupPulse(
                maximum_pulse_a2s=bound,
                minimum_pre_arcing_a2s=11,
                maximum_pulse_duration_s=0.01,
                rated_pulse_duration_s=0.02,
                stress_basis="Synthetic pulse",
                rating_basis="Synthetic pre-arcing",
                matching_conditions_basis="Synthetic matched conditions",
            ),
        )
        requirement = ComponentPowerRatingRequirement(
            id="fuse",
            reference="F1",
            expected_symbol="Device:Fuse",
            expected_footprint="Synthetic:Fuse_1206",
            expected_part_id="FUSE-SYNTHETIC",
            pins=("F1.1", "F1.2"),
            nets=("INPUT", "OUTPUT"),
            rated_power_w=1,
            derated_allowable_power_w=1,
            maximum_expected_power_w=0,
            maximum_utilization_fraction=1,
            rating_source="Synthetic rating",
            rating_conditions="Synthetic conditions",
            derating_basis="Synthetic derating",
            stress_basis="Synthetic stress",
            fuse_interrupting=rating,
        )
        checks = component_power_rating_checks(
            ComponentPowerRatingAnalysis(
                basis="Synthetic coordination", requirements=(requirement,)
            ),
            observed,
        )
        results = {
            name: next(c.status for c in checks if c.id.endswith("/" + name))
            for name in (
                "fuse-clearing-withstand",
                "fuse-clearing-time",
                "fuse-startup-pre-arcing",
            )
        }
        if any(status != expected for status in results.values()):
            raise ValueError(f"Native fuse coordination differs: {results}")
        log.event(
            f"fuse-coordination-fixture/{case}",
            "PASS",
            project=context.project,
            kicad_version=context.config.kicad_version,
            image=context.pinned,
            fixture_sha256=digest(context.fixture_root / "fuse-rating-control.kicad_sch"),
            results=",".join(f"{name}={status}" for name, status in sorted(results.items())),
        )
