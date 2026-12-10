"""Prepare and verify a release candidate in hosted CI."""

from __future__ import annotations

import os
from pathlib import Path

from .ci_hosted_electrical_lane import project_simulator
from .ci_hosted_support import HostedLog, checked_source
from .hwrepo.contracts import write_model
from .hwrepo.evidence import capture_source_state
from .hwrepo.packaging import package, verify
from .hwrepo.release import check
from .hwrepo.releasing import prepare
from .hwrepo.source_state_models import (
    SourceStateCaptureComparison,
    SourceStateCaptureComparisonStatus,
    SourceStateCaptureResult,
)


def _candidate_source_capture(
    root: Path, log: HostedLog, *, phase: str
) -> SourceStateCaptureResult:
    capture = capture_source_state(root)
    source = capture.source
    log.event(
        "candidate-source-capture",
        "PASS" if source is not None else "FAIL",
        phase=phase,
        capture_status=capture.status.value,
        commit=source.commit
        if source is not None and source.commit is not None
        else "LOCAL_UNBOUND",
        failure=capture.failure or "",
    )
    if source is None:
        raise ValueError(f"Hosted candidate {phase} source capture failed: {capture.failure}")
    return capture


def _check_candidate_dispatch_commit(capture: SourceStateCaptureResult, log: HostedLog) -> None:
    source = capture.source
    if source is None:
        raise ValueError("Hosted candidate dispatch check requires a captured source")
    dispatched_commit = os.environ.get("GITHUB_SHA")
    if not dispatched_commit:
        log.event("candidate-dispatch-commit", "SKIP", reason="GITHUB_SHA is unset")
        return
    if source.commit != dispatched_commit:
        observed_commit = source.commit or "LOCAL_UNBOUND"
        log.event(
            "candidate-dispatch-commit",
            "FAIL",
            reason="CHECKOUT_COMMIT_MISMATCH",
            expected_commit=dispatched_commit,
            observed_commit=observed_commit,
        )
        raise ValueError(
            "Checkout commit differs from dispatched source commit "
            f"(expected {dispatched_commit}, observed {observed_commit})"
        )
    log.event(
        "candidate-dispatch-commit",
        "PASS",
        expected_commit=dispatched_commit,
        observed_commit=str(dispatched_commit),
    )


def _verify_candidate_source_stable(
    before: SourceStateCaptureResult,
    after: SourceStateCaptureResult,
    log: HostedLog,
) -> None:
    comparison = SourceStateCaptureComparison.from_results(before, after)
    if comparison.status != SourceStateCaptureComparisonStatus.STABLE:
        log.event(
            "candidate-source-comparison",
            "FAIL",
            outcome=comparison.status.value,
        )
        raise ValueError(
            f"Hosted candidate source comparison did not remain stable: {comparison.status.value}"
        )
    log.event("candidate-source-comparison", "PASS", outcome=comparison.status.value)


def candidate_lane(root: Path, project: str, release_id: str, log: HostedLog) -> None:
    """Require dispatched identity and stable source through candidate verification."""
    source_before = _candidate_source_capture(root, log, phase="before")
    _check_candidate_dispatch_commit(source_before, log)
    simulator = project_simulator(root, project, log)
    log.event("candidate-prepare", "START", project=project, release_id=release_id)
    manifest = prepare(root, release_id, (project,), ngspice=simulator)
    readiness = check(root, manifest)
    write_model(log.directory / "readiness.json", readiness)
    if readiness.status != "PASS":
        raise ValueError(f"Release readiness failed: {readiness.issues}")
    archive = root / "build" / f"{release_id}.zip"
    write_model(
        log.directory / "package.json",
        package(root, f"build/releases/{release_id}/manifest.json", archive),
    )
    write_model(log.directory / "verified.json", verify(archive))
    checked_source(root, log)
    source_after = _candidate_source_capture(root, log, phase="after")
    _verify_candidate_source_stable(source_before, source_after, log)
    log.event("candidate-restore", "PASS", archive=str(archive))
