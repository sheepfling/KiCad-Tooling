"""Reconcile mapped PCB return identities with direct power requirements."""

from .pcb_return_component_inventory import return_component_identities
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
    for reference, (symbol, footprint) in return_component_identities(returns).items():
        expected = power_identities.get(reference)
        if expected is not None and (
            footprint != expected[1] or (symbol is not None and symbol != expected[0])
        ):
            raise ValueError(
                f"PCB return and direct power conflict on {reference} symbol or footprint"
            )
