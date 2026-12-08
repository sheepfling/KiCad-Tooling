"""Project-authored digital-peer voltage pin maps for contract consistency."""

from __future__ import annotations

from kicad_tooling.hwrepo.analysis_state_models import AnalysisNotApplicable, AnalysisPending

from .digital_peer_voltage_models import DigitalPeerVoltageAnalysis
from .electrical_contract_consistency import AuthoredPinNetAssignment


def digital_peer_voltage_authored_pin_net_assignments(
    analysis: DigitalPeerVoltageAnalysis | AnalysisNotApplicable | AnalysisPending | None,
) -> tuple[AuthoredPinNetAssignment, ...]:
    """Project exact driver and receiver pins into shared consistency rows."""
    if not isinstance(analysis, DigitalPeerVoltageAnalysis):
        return ()

    return tuple(
        AuthoredPinNetAssignment(
            pin=endpoint.pin,
            net=endpoint.net,
            source=f"digital peer voltage link {link.id!r} {role} pin map",
        )
        for link in analysis.links
        for role, endpoint in (("driver", link.driver), ("receiver", link.receiver))
    )
