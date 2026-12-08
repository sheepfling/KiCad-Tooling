"""Exact pin/net assignments authored by the test-access contract."""

from __future__ import annotations

from .analysis_state_models import AnalysisNotApplicable, AnalysisPending
from .electrical_contract_consistency import AuthoredPinNetAssignment
from .pcb_test_access_models import TestAccessAnalysis


def test_access_authored_pin_net_assignments(
    test_access: TestAccessAnalysis | AnalysisNotApplicable | AnalysisPending | None,
) -> tuple[AuthoredPinNetAssignment, ...]:
    """Return exact required test-access pin/net assignments for consistency checks."""
    if not isinstance(test_access, TestAccessAnalysis):
        return ()

    return tuple(
        AuthoredPinNetAssignment(
            pin=endpoint.pin,
            net=decision.net,
            source=f"test-access decision {decision.id!r} endpoint {endpoint.kind!r}",
        )
        for decision in test_access.decisions
        if decision.mode == "required"
        for endpoint in decision.endpoints
    )
