"""Verify fuse interruption against repeated native KiCad exports."""

from .ci_hosted_component_rating_context import ComponentRatingFixtureContext
from .ci_hosted_support import HostedLog
from .hwrepo.component_power_ratings import component_power_rating_checks
from .hwrepo.component_rating_models import (
    ComponentPowerRatingAnalysis,
    ComponentPowerRatingRequirement,
)
from .hwrepo.evidence import digest
from .hwrepo.fuse_interrupting_models import FuseInterruptingRating
from .hwrepo.native_report_parsing import read_netlist


def verify_fuse_rating_fixture(context: ComponentRatingFixtureContext, log: HostedLog) -> None:
    observed = read_netlist(context.output / "fuse.first.netlist.xml")
    repeated = read_netlist(context.output / "fuse.repeat.netlist.xml")
    if observed != repeated:
        raise ValueError("Native fuse exports differ")
    fixture_hash = digest(context.fixture_root / "fuse-rating-control.kicad_sch")
    for case, current, expected in (("control", 500, "PASS"), ("fault", 501, "FAIL")):
        rating = FuseInterruptingRating(
            circuit_kind="DC",
            rated_circuit_kind="DC",
            maximum_circuit_voltage_v=24,
            rated_interrupting_voltage_v=32,
            prospective_fault_current_a=current,
            rated_interrupting_current_a=500,
            fault_basis="Synthetic fault current",
            rating_basis="Synthetic breaking capacity",
            conditions_basis="Synthetic DC conditions",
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
                basis="Synthetic fuse review", requirements=(requirement,)
            ),
            observed,
        )
        result = next(c for c in checks if c.id.endswith("/fuse-interrupting-current"))
        if result.status != expected or any(
            c.status != "PASS" for c in checks if not c.id.endswith("/fuse-interrupting-current")
        ):
            raise ValueError("Native fuse rating control or fault differs")
        log.event(
            f"fuse-rating-fixture/{case}",
            "PASS",
            project=context.project,
            kicad_version=context.config.kicad_version,
            image=context.pinned,
            fixture_sha256=fixture_hash,
            interrupting_status=result.status,
            netlist_sha256=digest(context.output / "fuse.first.netlist.xml"),
        )
