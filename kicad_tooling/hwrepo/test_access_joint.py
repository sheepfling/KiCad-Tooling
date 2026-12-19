"""Check that one approved access alternative satisfies every requested stage."""

from pathlib import Path

from .electrical_report_models import ElectricalCheck
from .netlist_contract_models import NetlistContract
from .pcb_connectivity_snapshot import PcbConnectivitySnapshot
from .pcb_test_access_models import PcbAccessAnalysis, TestAccessAnalysis
from .test_access import (
    evaluate_test_access_checks,
    pcb_accessibility_checks,
    pcb_probe_envelope_checks,
)
from .test_access_copper import test_access_copper_checks


def test_access_joint_checks(
    spec: TestAccessAnalysis,
    observed: NetlistContract,
    board: PcbAccessAnalysis,
    board_path: Path,
    snapshot: PcbConnectivitySnapshot | None,
    *,
    check_probe: bool = True,
    check_copper: bool = True,
) -> tuple[ElectricalCheck, ...]:
    """Require the same endpoint to satisfy all available stages for an any-of decision."""
    checks: list[ElectricalCheck] = []
    for decision in spec.decisions:
        if (
            decision.mode != "required"
            or decision.selection != "any"
            or len(decision.endpoints) < 2
        ):
            continue
        matches: list[str] = []
        pending: list[str] = []
        for endpoint in decision.endpoints:
            single = decision.model_copy(update={"selection": "all", "endpoints": (endpoint,)})
            scoped = spec.model_copy(update={"decisions": (single,)})
            stages = (
                *evaluate_test_access_checks(scoped, observed),
                *pcb_accessibility_checks(scoped, board, board_path),
            )
            if check_copper and endpoint.copper_target is not None:
                stages += test_access_copper_checks(
                    scoped, observed, snapshot, evidence_valid=snapshot is not None
                )
            if check_probe and endpoint.probe_envelope is not None:
                if snapshot is None:
                    stages += (
                        ElectricalCheck(
                            id="test-access/joint/probe-evidence",
                            status="NOT_RUN",
                            detail="Native probe evidence is unavailable.",
                        ),
                    )
                else:
                    scoped_snapshot = snapshot.model_copy(
                        update={
                            "access_probe_observations": tuple(
                                item
                                for item in snapshot.access_probe_observations
                                if item.endpoint.casefold() == endpoint.pin.casefold()
                            )
                        }
                    )
                    stages += pcb_probe_envelope_checks(scoped, scoped_snapshot)
            if all(stage.status == "PASS" for stage in stages):
                matches.append(endpoint.pin)
            elif not any(stage.status == "FAIL" for stage in stages):
                pending.append(endpoint.pin)
        checks.append(
            ElectricalCheck(
                id=f"test-access/joint/{decision.id}",
                status="PASS" if matches else "NOT_RUN" if pending else "FAIL",
                detail=(
                    f"Endpoints satisfying all requested access stages: {', '.join(matches)}."
                    if matches
                    else f"Access evidence remains incomplete for: {', '.join(pending)}."
                    if pending
                    else "No single approved endpoint satisfies all requested access stages."
                ),
            )
        )
    return tuple(checks)
