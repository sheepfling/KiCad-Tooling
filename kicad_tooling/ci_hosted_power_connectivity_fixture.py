"""Verify authored source and load membership on a native synthetic export."""

from .ci_hosted_component_rating_context import ComponentRatingFixtureContext
from .ci_hosted_support import HostedLog
from .hwrepo.evidence import digest
from .hwrepo.native_report_parsing import read_netlist
from .hwrepo.power_connectivity import power_connectivity_checks
from .hwrepo.power_connectivity_models import (
    PowerConnectivityAnalysis,
    PowerConnectivityRailRequirement,
    PowerLoadConnectivityRequirement,
    PowerPinEndpointRequirement,
    PowerSourceGroupRequirement,
)


def verify_power_connectivity_fixture(
    context: ComponentRatingFixtureContext, log: HostedLog
) -> None:
    observed = read_netlist(context.output / "bypass.first.netlist.xml")
    if observed != read_netlist(context.output / "bypass.repeat.netlist.xml"):
        raise ValueError("Native power connectivity exports differ")
    source = PowerPinEndpointRequirement(
        id="source",
        reference="F1",
        symbol="Device:Fuse",
        footprint="Synthetic:Fuse_1206",
        pins=("F1.1",),
    )
    load = PowerPinEndpointRequirement(
        id="load",
        reference="R1",
        symbol="Device:R",
        footprint="Synthetic:R_0603",
        pins=("R1.1",),
    )
    for case, net, expected in (("control", "INPUT", "PASS"), ("fault", "OUTPUT", "FAIL")):
        rail = PowerConnectivityRailRequirement(
            id="rail",
            basis="Synthetic rail",
            net=net,
            source_groups=(
                PowerSourceGroupRequirement(
                    id="source",
                    basis="Synthetic source",
                    selection="all",
                    endpoints=(source,),
                ),
            ),
            loads=(
                PowerLoadConnectivityRequirement(
                    id="load",
                    basis="Synthetic load",
                    endpoints=(load,),
                ),
            ),
        )
        checks = power_connectivity_checks(
            PowerConnectivityAnalysis(basis="Synthetic membership", rails=(rail,)), observed
        )
        if len(checks) != 2 or any(check.status != expected for check in checks):
            raise ValueError(f"Native power membership {case} differs: {checks}")
        log.event(
            f"power-connectivity-fixture/{case}",
            "PASS",
            project=context.project,
            kicad_version=context.config.kicad_version,
            image=context.pinned,
            fixture_sha256=digest(context.fixture_root / "fuse-bypass.kicad_sch"),
            netlist_sha256=digest(context.output / "bypass.first.netlist.xml"),
            membership_status=expected,
        )
