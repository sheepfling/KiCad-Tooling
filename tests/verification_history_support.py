"""Shared synthetic saved-snapshot fixtures for verification-history tests."""

from __future__ import annotations

import subprocess
from pathlib import Path
from typing import Literal

from kicad_tooling.hwrepo.contracts import read_model, write_model
from kicad_tooling.hwrepo.evidence import digest
from kicad_tooling.hwrepo.findings_view_models import FindingsViewReport, ReviewFinding
from kicad_tooling.hwrepo.models import (
    CheckEvidence,
    ReleaseArtifact,
    ReleaseArtifactKind,
    ReleaseClass,
    ReleaseManifest,
    ReleaseStatus,
    ValidationSummary,
)
from kicad_tooling.hwrepo.project_configuration_sources import (
    capture_project_configuration_by_id,
)
from kicad_tooling.hwrepo.project_models import ProjectKind
from kicad_tooling.hwrepo.project_verification_report_models import ProjectVerificationReport
from kicad_tooling.hwrepo.review_overview_models import OverviewItem, ReviewOverviewReport
from kicad_tooling.hwrepo.source_state_models import SourceHashInventory
from kicad_tooling.validate import hashes
from tests.native_environment_support import native_runtime_environment_receipt
from tests.verify_support import native_summary

MANIFEST = "examples/projects/controller/project.json"


def commit_synthetic_source(root: Path) -> None:
    """Create the Git anchor required for saved release-readiness capture."""
    subprocess.run(
        ("git", "-C", str(root), "symbolic-ref", "HEAD", "refs/heads/master"), check=True
    )
    subprocess.run(
        (
            "git",
            "-C",
            str(root),
            "-c",
            "user.name=Test",
            "-c",
            "user.email=test@example.invalid",
            "commit",
            "-qm",
            "Synthetic release source",
        ),
        check=True,
    )


def saved_snapshot(root: Path, name: str, source: SourceHashInventory, *, later: bool) -> Path:
    native_dir = root / "build/native-history" / name
    native_dir.mkdir(parents=True)
    configuration_sources = capture_project_configuration_by_id(root, "controller")
    checks = {
        "source_scope": CheckEvidence(status="PASS", source_hashes=source),
        "source_unchanged": CheckEvidence(status="PASS", source_hashes=source),
        "project_configuration_sources": CheckEvidence(
            status="PASS",
            files=tuple(configuration_sources.source_hashes),
            source_hashes=configuration_sources.source_hashes,
        ),
        "erc": CheckEvidence(status="PASS" if later else "FAIL", findings=0 if later else 1),
        "drc": CheckEvidence(status="NOT_RUN" if later else "PASS"),
    }
    native = ValidationSummary(
        timestamp_utc="2026-10-30T00:00:00Z",
        checked_commit=("b" if later else "a") * 40,
        project_id="controller",
        project_kind=ProjectKind.PCB,
        toolchains_catalog_source=configuration_sources.toolchains_catalog_source,
        checks=checks,
        status="PASS" if later else "FAIL",
        artifacts_sha256={},
    )
    write_model(native_dir / "summary.json", native)
    findings_dir = root / "build/findings-history" / name
    findings_dir.mkdir(parents=True)
    findings = FindingsViewReport(
        project_id="controller",
        native_status="PASS" if later else "FAIL",
        lint_status="NOT_SUPPLIED",
        native_summary=(native_dir / "summary.json").relative_to(root).as_posix(),
        native_summary_sha256=digest(native_dir / "summary.json"),
        source_hashes=source,
        findings=(
            ReviewFinding(
                origin="DESIGN_LINT",
                rule="power.return",
                severity="warning",
                title="Return path",
                fingerprint=("2" if later else "1") * 64,
                evidence={"net": ("GND" if later else "RETURN",)},
            ),
        ),
        output_directory=str(findings_dir),
    )
    write_model(findings_dir / "review.json", findings)
    directory = root / "build/review-overview" / name
    directory.mkdir(parents=True)
    (directory / "index.html").write_text("<html>saved overview</html>", encoding="utf-8")
    items = (
        OverviewItem(
            kind="native",
            selected_path=(native_dir / "summary.json").relative_to(root).as_posix(),
            status=native.status,
            freshness="CURRENT",
            report_sha256=digest(native_dir / "summary.json"),
            source_commit=native.checked_commit,
            source_hashes=source,
        ),
        OverviewItem(
            kind="findings",
            selected_path=(findings_dir / "review.json").relative_to(root).as_posix(),
            status="Native PASS" if later else "Native FAIL",
            freshness="CURRENT",
            report_sha256=digest(findings_dir / "review.json"),
            source_hashes=source,
        ),
    )
    report = ReviewOverviewReport(
        project_id="controller",
        project_manifest=MANIFEST,
        project_manifest_sha256=digest(root / MANIFEST),
        toolchain_id="kicad-10.0.5",
        kicad_version="10.0.5",
        toolchains_catalog_source=configuration_sources.toolchains_catalog_source,
        current_source_hashes=source,
        items=items,
        output_directory=str(directory),
        artifacts_sha256={"index.html": digest(directory / "index.html")},
    )
    write_model(directory / "overview.json", report)
    return directory / "overview.json"


def add_verification(
    root: Path,
    overview_path: Path,
    *,
    status: Literal["PASS", "FAIL"],
    with_native: bool,
) -> Path:
    """Attach one typed verification receipt to a saved history overview."""
    directory = root / "build/verify-history" / overview_path.parent.name
    directory.mkdir(parents=True)
    receipt = directory / "verification.json"
    write_model(
        receipt,
        ProjectVerificationReport(
            project_id="controller",
            depth="native" if with_native else "portable",
            status=status,
            run_directory=str(directory),
            native=native_summary("FAIL") if with_native else None,
        ),
    )
    if with_native:
        write_model(
            directory / "runtime-environment.json",
            native_runtime_environment_receipt("kicad@sha256:" + "f" * 64),
        )
    overview = read_model(overview_path, ReviewOverviewReport)
    item = OverviewItem(
        kind="verification",
        selected_path=receipt.relative_to(root).as_posix(),
        status=status,
        freshness="UNKNOWN",
        report_sha256=digest(receipt),
    )
    write_model(overview_path, overview.model_copy(update={"items": (*overview.items, item)}))
    return receipt


def verification_history_fixtures(root: Path) -> tuple[Path, Path, Path, Path]:
    """Create two saved overview anchors and a pair of scoped release manifests."""
    from kicad_tooling.hwrepo.discovery import load_config

    config = load_config(root, MANIFEST)
    current = hashes(root, config.source_roots)
    historical = dict(current)
    changed_path = next(iter(historical))
    historical[changed_path] = "a" * 64
    baseline = saved_snapshot(root, "baseline", historical, later=False)
    candidate = saved_snapshot(root, "candidate", current, later=True)
    release_dir = root / "releases"
    release_dir.mkdir(exist_ok=True)
    output = root / "build/release-artifacts" / "candidate.txt"
    output.parent.mkdir(parents=True)
    output.write_text("candidate export", encoding="utf-8")
    for name, commit, sha in (
        ("baseline", "a" * 40, "0" * 64),
        ("candidate", "b" * 40, digest(output)),
    ):
        write_model(
            release_dir / f"{name}.json",
            ReleaseManifest(
                release_id=f"review-{name}",
                release_class=ReleaseClass.ENGINEERING_REVIEW,
                status=ReleaseStatus.CANDIDATE,
                source_commit=commit,
                toolchain_id="kicad-10.0.5",
                projects=("controller",),
                libraries=(),
                interfaces=(),
                artifacts=(
                    ReleaseArtifact(
                        id="drawing",
                        kind=ReleaseArtifactKind.SCHEMATIC_EXPORT,
                        path=output.relative_to(root).as_posix(),
                        sha256=sha,
                        intended_use="Synthetic history test",
                    ),
                ),
            ),
        )
    return baseline, candidate, release_dir / "baseline.json", release_dir / "candidate.json"
