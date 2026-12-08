"""Project-authored RS-485 endpoint pin assignments for contract checks."""

from __future__ import annotations

from kicad_tooling.hwrepo.analysis_state_models import AnalysisNotApplicable, AnalysisPending

from .electrical_contract_consistency import AuthoredPinNetAssignment
from .rs485_models import Rs485Analysis


def rs485_authored_pin_net_assignments(
    analysis: Rs485Analysis | AnalysisNotApplicable | AnalysisPending | None,
) -> tuple[AuthoredPinNetAssignment, ...]:
    """Project each exact RS-485 endpoint pin/net map into consistency rows."""
    if not isinstance(analysis, Rs485Analysis):
        return ()

    return tuple(
        AuthoredPinNetAssignment(
            pin=pin.pin,
            net=pin.net,
            source=(f"RS-485 bus {bus.id!r} endpoint {endpoint.id!r} {pin.role} pin map"),
        )
        for bus in analysis.buses
        for endpoint in bus.endpoints
        for pin in endpoint.pins
    )
