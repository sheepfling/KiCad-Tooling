"""Verification manifest changes after parsing remain visible as stale evidence."""

from __future__ import annotations

from pathlib import Path

import pytest

from kicad_tooling.hwrepo.evidence import digest
from kicad_tooling.hwrepo.project_verification_report_models import ProjectVerificationReport
from kicad_tooling.hwrepo.review_overview_evidence import ReviewContext
from kicad_tooling.hwrepo.review_overview_verification import inspect_verification
from kicad_tooling.hwrepo.verification_receipts import (
    LegacyVerificationOutputManifest,
    VerificationOutputManifestRead,
    VerificationOutputManifestReadState,
)

pytestmark = pytest.mark.evidence_lint


def test_manifest_change_after_capture_marks_verification_overview_stale(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    root = tmp_path / "checkout"
    directory = root / "build/verify/run-1"
    directory.mkdir(parents=True)
    for name, content in (
        ("verification.txt", b"FAIL\n"),
        ("run.json", b"{}\n"),
        ("events.log", b"verification complete\n"),
    ):
        (directory / name).write_bytes(content)
    report_path = directory / "verification.json"
    report = ProjectVerificationReport(
        project_id="demo",
        depth="portable",
        run_directory=str(directory),
        status="FAIL",
    )
    report_path.write_text(report.model_dump_json() + "\n", encoding="utf-8")
    source_hashes = {"projects/demo/project.json": "a" * 64}
    manifest_path = directory / "verification-artifacts.json"
    manifest = LegacyVerificationOutputManifest(
        report_sha256=digest(report_path),
        source_stable=True,
        source_hashes=source_hashes,
        artifacts_sha256={
            name: digest(directory / name)
            for name in ("events.log", "run.json", "verification.txt")
        },
    )
    manifest_path.write_text(manifest.model_dump_json() + "\n", encoding="utf-8")
    context = ReviewContext(
        root=root,
        project_id="demo",
        config=None,  # type: ignore[arg-type]
        source_hashes=source_hashes,
    )

    from kicad_tooling.hwrepo import review_overview_verification as verification

    monkeypatch.setattr(verification, "checkout_input_hashes", lambda _: source_hashes)
    monkeypatch.setattr(verification, "artifact_issues", lambda *_: ())
    original_checked_link = verification.checked_link

    def change_after_capture(
        current_context: ReviewContext,
        path: Path,
        label: str,
        expected: str | None = None,
    ):
        if label == "Verification hash manifest":
            path.write_bytes(path.read_bytes() + b"\nchanged after capture\n")
        return original_checked_link(current_context, path, label, expected)

    monkeypatch.setattr(verification, "checked_link", change_after_capture)
    item = inspect_verification(context, report_path)

    assert item.freshness == "STALE"
    assert "Verification artifact manifest changed or is missing." in item.issues


def test_unreadable_manifest_is_unavailable_instead_of_stale(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    root = tmp_path / "checkout"
    directory = root / "build/verify/run-1"
    directory.mkdir(parents=True)
    report_path = directory / "verification.json"
    report = ProjectVerificationReport(
        project_id="demo",
        depth="portable",
        run_directory=str(directory),
        status="PASS",
    )
    report_path.write_text(report.model_dump_json() + "\n", encoding="utf-8")
    context = ReviewContext(
        root=root,
        project_id="demo",
        config=None,  # type: ignore[arg-type]
        source_hashes={},
    )

    from kicad_tooling.hwrepo import review_overview_verification as verification

    monkeypatch.setattr(
        verification,
        "inspect_verification_output_manifest",
        lambda *_: VerificationOutputManifestRead(
            status=VerificationOutputManifestReadState.UNAVAILABLE,
            detail="fixture unavailable",
        ),
    )

    item = inspect_verification(context, report_path)

    assert item.freshness == "UNAVAILABLE"
    assert "Verification artifact manifest could not be read reliably." in item.issues


def test_manifest_absent_at_overview_time_is_unknown(
    tmp_path: Path,
) -> None:
    root = tmp_path / "checkout"
    directory = root / "build/verify/run-1"
    directory.mkdir(parents=True)
    report_path = directory / "verification.json"
    report = ProjectVerificationReport(
        project_id="demo",
        depth="portable",
        run_directory=str(directory),
        status="PASS",
    )
    report_path.write_text(report.model_dump_json() + "\n", encoding="utf-8")
    context = ReviewContext(
        root=root,
        project_id="demo",
        config=None,  # type: ignore[arg-type]
        source_hashes={},
    )

    item = inspect_verification(context, report_path)

    assert item.freshness == "UNKNOWN"
    assert any("no standalone source hash inventory" in issue for issue in item.issues)
