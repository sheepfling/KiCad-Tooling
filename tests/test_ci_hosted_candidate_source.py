"""Hosted release candidates bind dispatch and completion to typed source."""

from __future__ import annotations

import json
from pathlib import Path
from types import SimpleNamespace

import pytest

from kicad_tooling import ci_hosted
from kicad_tooling.ci_hosted import HostedLog, candidate_lane
from kicad_tooling.ci_hosted_candidate import candidate_lane as candidate_owner
from kicad_tooling.hwrepo.source_state_models import (
    SourceState,
    SourceStateCaptureResult,
    SourceStateCaptureStatus,
)


def _captured(commit: str) -> SourceStateCaptureResult:
    return SourceStateCaptureResult(
        status=SourceStateCaptureStatus.CAPTURED,
        source=SourceState(commit=commit, clean=True),
    )


def _unavailable() -> SourceStateCaptureResult:
    return SourceStateCaptureResult(
        status=SourceStateCaptureStatus.UNAVAILABLE,
        error_type="OSError",
        detail="synthetic Git inspection failure",
    )


def _events(root: Path, lane: str) -> list[dict[str, object]]:
    return [
        json.loads(line)
        for line in (root / "build/ci-hosted" / lane / "events.jsonl")
        .read_text(encoding="utf-8")
        .splitlines()
    ]


def test_hosted_candidate_surface_reexports_the_focused_owner() -> None:
    assert ci_hosted.candidate_lane is candidate_owner


def _mock_candidate_operations(monkeypatch: pytest.MonkeyPatch, root: Path) -> None:
    monkeypatch.setattr(
        "kicad_tooling.ci_hosted_candidate.project_simulator",
        lambda *_args: "ngspice",
    )
    monkeypatch.setattr("kicad_tooling.ci_hosted_candidate.checked_source", lambda *_args: None)
    monkeypatch.setattr("kicad_tooling.ci_hosted_candidate.write_model", lambda *_args: None)
    monkeypatch.setattr(
        "kicad_tooling.ci_hosted_candidate.prepare",
        lambda *_args, **_kwargs: SimpleNamespace(release_id="review-candidate"),
    )
    monkeypatch.setattr(
        "kicad_tooling.ci_hosted_candidate.check",
        lambda *_args: SimpleNamespace(status="PASS", issues=()),
    )
    monkeypatch.setattr(
        "kicad_tooling.ci_hosted_candidate.package",
        lambda *_args: SimpleNamespace(status="PASS"),
    )
    monkeypatch.setattr(
        "kicad_tooling.ci_hosted_candidate.verify",
        lambda *_args: SimpleNamespace(status="PASS"),
    )


def test_candidate_lane_records_dispatch_and_stable_source(
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    commit = "a" * 40
    monkeypatch.setenv("GITHUB_SHA", commit)
    monkeypatch.setattr(
        "kicad_tooling.ci_hosted_candidate.capture_source_state",
        lambda _root: _captured(commit),
    )
    _mock_candidate_operations(monkeypatch, tmp_path)

    candidate_lane(tmp_path, "controller", "review-candidate", HostedLog(tmp_path, "candidate"))

    events = _events(tmp_path, "candidate")
    assert [
        event["capture_status"] for event in events if event["stage"] == "candidate-source-capture"
    ] == [
        "CAPTURED",
        "CAPTURED",
    ]
    assert any(
        event["stage"] == "candidate-dispatch-commit" and event["status"] == "PASS"
        for event in events
    )
    assert any(
        event["stage"] == "candidate-source-comparison" and event["outcome"] == "STABLE"
        for event in events
    )


def test_candidate_lane_keeps_dispatch_mismatch_distinct_from_capture_failure(
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    monkeypatch.setenv("GITHUB_SHA", "b" * 40)
    monkeypatch.setattr(
        "kicad_tooling.ci_hosted_candidate.capture_source_state",
        lambda _root: _captured("a" * 40),
    )
    monkeypatch.setattr(
        "kicad_tooling.ci_hosted_candidate.project_simulator",
        lambda *_args: pytest.fail("candidate work must stop before dispatch mismatch"),
    )
    log = HostedLog(tmp_path, "mismatch")

    with pytest.raises(ValueError, match="Checkout commit differs from dispatched source commit"):
        candidate_lane(tmp_path, "controller", "review-candidate", log)

    events = _events(tmp_path, "mismatch")
    assert any(
        event["stage"] == "candidate-dispatch-commit"
        and event["reason"] == "CHECKOUT_COMMIT_MISMATCH"
        for event in events
    )
    assert not any(event["stage"] == "candidate-prepare" for event in events)


def test_candidate_lane_fails_closed_when_initial_source_capture_is_unavailable(
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    monkeypatch.setenv("GITHUB_SHA", "a" * 40)
    monkeypatch.setattr(
        "kicad_tooling.ci_hosted_candidate.capture_source_state",
        lambda _root: _unavailable(),
    )
    log = HostedLog(tmp_path, "capture-failure")

    with pytest.raises(
        ValueError, match="before source capture failed: unavailable source capture"
    ):
        candidate_lane(tmp_path, "controller", "review-candidate", log)

    events = _events(tmp_path, "capture-failure")
    assert any(
        event["stage"] == "candidate-source-capture"
        and event["phase"] == "before"
        and event["capture_status"] == "UNAVAILABLE"
        for event in events
    )
    assert not any(event["stage"] == "candidate-dispatch-commit" for event in events)


def test_candidate_lane_rejects_source_change_during_candidate_work(
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    monkeypatch.setenv("GITHUB_SHA", "a" * 40)
    captures = iter((_captured("a" * 40), _captured("b" * 40)))
    monkeypatch.setattr(
        "kicad_tooling.ci_hosted_candidate.capture_source_state",
        lambda _root: next(captures),
    )
    _mock_candidate_operations(monkeypatch, tmp_path)
    log = HostedLog(tmp_path, "source-change")

    with pytest.raises(ValueError, match="source comparison did not remain stable: CHANGED"):
        candidate_lane(tmp_path, "controller", "review-candidate", log)

    events = _events(tmp_path, "source-change")
    assert any(
        event["stage"] == "candidate-source-comparison" and event["outcome"] == "CHANGED"
        for event in events
    )
    assert not any(event["stage"] == "candidate-restore" for event in events)


def test_candidate_lane_reports_final_capture_failure_separately(
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    commit = "a" * 40
    monkeypatch.setenv("GITHUB_SHA", commit)
    captures = iter((_captured(commit), _unavailable()))
    monkeypatch.setattr(
        "kicad_tooling.ci_hosted_candidate.capture_source_state",
        lambda _root: next(captures),
    )
    _mock_candidate_operations(monkeypatch, tmp_path)
    log = HostedLog(tmp_path, "final-capture-failure")

    with pytest.raises(ValueError, match="after source capture failed: unavailable source capture"):
        candidate_lane(tmp_path, "controller", "review-candidate", log)

    events = _events(tmp_path, "final-capture-failure")
    assert any(
        event["stage"] == "candidate-source-capture"
        and event["phase"] == "after"
        and event["capture_status"] == "UNAVAILABLE"
        for event in events
    )
    assert not any(event["stage"] == "candidate-source-comparison" for event in events)
