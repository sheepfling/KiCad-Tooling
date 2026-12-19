"""Reconcile mapped PCB return identities with direct power requirements."""

from .pcb_return_path_models import PcbReturnPathsAnalysis
from .power_connectivity_models import PowerConnectivityAnalysis


def validate_return_power_identities(
    returns: PcbReturnPathsAnalysis, power: PowerConnectivityAnalysis
) -> None:
    """Reject conflicting symbols or footprints for shared references."""
    power_identities = {
        endpoint.reference.casefold(): (endpoint.symbol, endpoint.footprint)
        for rail in power.rails
        for endpoint in (
            *(item for group in rail.source_groups for item in group.endpoints),
            *(item for load in rail.loads for item in load.endpoints),
        )
    }
    for domain in returns.domains:
        for reference, footprint, identity in (
            *(
                (item.pad.split(".", 1)[0], item.footprint, item.schematic_identity)
                for item in domain.endpoints
            ),
            *((item.reference, item.footprint, item.schematic_identity) for item in domain.bonds),
        ):
            expected = power_identities.get(reference.casefold())
            if expected is not None and (
                footprint != expected[1]
                or (identity is not None and identity.symbol != expected[0])
            ):
                raise ValueError(
                    f"PCB return and direct power conflict on {reference} symbol or footprint"
                )
