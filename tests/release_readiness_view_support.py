"""Synthetic release and overview inputs for readiness tests."""

from __future__ import annotations

from pathlib import Path

from kicad_tooling.git import git_output
from kicad_tooling.hwrepo.contracts import read_model, write_model
from kicad_tooling.hwrepo.discovery import load_config
from kicad_tooling.hwrepo.evidence import digest
from kicad_tooling.hwrepo.models import (
    ReleaseArtifact,
    ReleaseArtifactKind,
    ReleaseClass,
    ReleaseManifest,
    ReleaseStatus,
    ValidationSummary,
)
from kicad_tooling.hwrepo.review_overview_models import ReviewOverviewReport
from kicad_tooling.validate import hashes
from tests.verification_history_support import commit_synthetic_source, saved_snapshot


def _release(root: Path) -> Path:
    commit_synthetic_source(root)
    artifact = root / "build/release-artifacts/drawing.txt"
    artifact.parent.mkdir(parents=True, exist_ok=True)
    artifact.write_text("retained drawing", encoding="utf-8")
    manifest = root / "build/releases/readiness/manifest.json"
    manifest.parent.mkdir(parents=True, exist_ok=True)
    write_model(
        manifest,
        ReleaseManifest(
            release_id="readiness",
            release_class=ReleaseClass.ENGINEERING_REVIEW,
            status=ReleaseStatus.CANDIDATE,
            source_commit=git_output(root, "rev-parse", "HEAD"),
            toolchain_id="kicad-10.0.5",
            projects=("controller",),
            libraries=(),
            interfaces=(),
            artifacts=(
                ReleaseArtifact(
                    id="drawing",
                    kind=ReleaseArtifactKind.SCHEMATIC_EXPORT,
                    path=artifact.relative_to(root).as_posix(),
                    sha256=digest(artifact),
                    intended_use="Synthetic history test",
                ),
            ),
        ),
    )
    return manifest


def _matching_overview(root: Path, name: str) -> Path:

    config = load_config(root, "examples/projects/controller/project.json")
    overview_path = saved_snapshot(root, name, hashes(root, config.source_roots), later=True)
    overview = read_model(overview_path, ReviewOverviewReport)
    native_item = next(item for item in overview.items if item.kind == "native")
    assert native_item.selected_path is not None
    native_path = root / native_item.selected_path
    native = read_model(native_path, ValidationSummary)
    commit = git_output(root, "rev-parse", "HEAD")
    write_model(native_path, native.model_copy(update={"checked_commit": commit}))
    items = tuple(
        item.model_copy(update={"source_commit": commit, "report_sha256": digest(native_path)})
        if item.kind == "native"
        else item
        for item in overview.items
    )
    write_model(overview_path, overview.model_copy(update={"items": items}))
    return overview_path
