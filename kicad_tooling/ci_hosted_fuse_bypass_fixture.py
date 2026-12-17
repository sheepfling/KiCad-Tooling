"""Verify resistive fuse bypass screening on repeated native exports."""

from .ci_hosted_component_rating_context import ComponentRatingFixtureContext
from .ci_hosted_support import HostedLog
from .hwrepo.component_power_ratings import component_power_rating_checks
from .hwrepo.component_rating_models import (
    ComponentPowerRatingAnalysis,
    ComponentPowerRatingRequirement,
)
from .hwrepo.evidence import digest
from .hwrepo.fuse_bypass_models import FuseBypassScreen
from .hwrepo.fuse_interrupting_models import FuseInterruptingRating
from .hwrepo.native_report_parsing import read_netlist


def verify_fuse_bypass_fixture(context: ComponentRatingFixtureContext, log: HostedLog) -> None:
    observed = read_netlist(context.output / "bypass.first.netlist.xml")
    if observed != read_netlist(context.output / "bypass.repeat.netlist.xml"):
        raise ValueError("Native fuse bypass exports differ")
    for case, ceiling, expected in (("control", 0.1, "PASS"), ("fault", 0.2, "FAIL")):
        rating = FuseInterruptingRating(
            circuit_kind="DC",
            rated_circuit_kind="DC",
            maximum_circuit_voltage_v=24,
            rated_interrupting_voltage_v=32,
            prospective_fault_current_a=500,
            rated_interrupting_current_a=500,
            fault_basis="Synthetic fault current",
            rating_basis="Synthetic breaking capacity",
            conditions_basis="Synthetic DC conditions",
            bypass=FuseBypassScreen(
                maximum_parts=1, maximum_resistance_ohm=ceiling, basis="Synthetic bypass bound"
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
                basis="Synthetic bypass review", requirements=(requirement,)
            ),
            observed,
        )
        result = next(check for check in checks if check.id.endswith("/fuse-resistive-bypass"))
        if result.status != expected or any(
            check.status != "PASS" for check in checks if check is not result
        ):
            raise ValueError(f"Native fuse bypass {case} differs: {checks}")
        log.event(
            f"fuse-bypass-fixture/{case}",
            "PASS",
            project=context.project,
            kicad_version=context.config.kicad_version,
            image=context.pinned,
            fixture_sha256=digest(context.fixture_root / "fuse-bypass.kicad_sch"),
            netlist_sha256=digest(context.output / "bypass.first.netlist.xml"),
            bypass_status=result.status,
        )
