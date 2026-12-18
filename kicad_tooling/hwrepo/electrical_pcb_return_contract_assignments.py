"""Project-authored PCB return pad-to-schematic pin assignments."""

from __future__ import annotations

from kicad_tooling.hwrepo.analysis_state_models import AnalysisNotApplicable, AnalysisPending

from .authored_pin_net_assignment import AuthoredPinNetAssignment
from .pcb_return_path_models import PcbReturnPathsAnalysis


def pcb_return_authored_pin_net_assignments(
    analysis: PcbReturnPathsAnalysis | AnalysisNotApplicable | AnalysisPending | None,
) -> tuple[AuthoredPinNetAssignment, ...]:
    """Return only explicitly mapped schematic pins for required PCB return endpoints."""
    if not isinstance(analysis, PcbReturnPathsAnalysis):
        return ()

    endpoints = tuple(
        AuthoredPinNetAssignment(
            pin=endpoint.schematic_pin,
            net=endpoint.net,
            source=f"PCB return domain {domain.id!r} endpoint {endpoint.pad!r}",
        )
        for domain in analysis.domains
        for endpoint in domain.endpoints
        if endpoint.schematic_pin is not None
    )
    bonds = tuple(
        AuthoredPinNetAssignment(
            pin=pin, net=net, source=f"PCB return domain {domain.id!r} bond {bond.reference!r}"
        )
        for domain in analysis.domains
        for bond in domain.bonds
        for pin, net in bond.schematic_nets.items()
    )
    return endpoints + bonds
