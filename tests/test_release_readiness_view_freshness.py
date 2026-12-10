"""Guard the saved readiness view's final input-freshness barrier."""

from __future__ import annotations

import hashlib
import subprocess
from collections.abc import Callable
from datetime import date
from pathlib import Path
from typing import cast

import pytest

from kicad_tooling.git import git_output
from kicad_tooling.hwrepo import release_readiness_view
from kicad_tooling.hwrepo.contracts import write_model
from kicad_tooling.hwrepo.evidence import digest
from kicad_tooling.hwrepo.models import (
    ReleaseArtifact,
    ReleaseArtifactKind,
    ReleaseClass,
    ReleaseManifest,
    ReleaseStatus,
)
from kicad_tooling.hwrepo.release import load_release_repository_capture
from kicad_tooling.hwrepo.release_report_models import ReleaseReadinessReport
from tests.mcp_parity_support import parity_workspace

pytestmark = pytest.mark.template_checkout


def _release(root: Path) -> tuple[Path, Path]:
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
    artifact = root / "build/release-artifacts/drawing.txt"
    artifact.parent.mkdir(parents=True, exist_ok=True)
    artifact.write_text("retained drawing", encoding="utf-8")
    manifest_path = root / "build/releases/readiness/manifest.json"
    manifest_path.parent.mkdir(parents=True, exist_ok=True)
    write_model(
        manifest_path,
        ReleaseManifest(
            release_id="readiness-freshness",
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
                    intended_use="Synthetic freshness regression",
                ),
            ),
        ),
    )
    return manifest_path, artifact


def test_final_source_and_artifact_changes_mark_saved_readiness_unstable(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    root, _, _ = parity_workspace(tmp_path)
    manifest_path, artifact = _release(root)
    manifest = ReleaseManifest.model_validate_json(manifest_path.read_text(encoding="utf-8"))
    capture = load_release_repository_capture(root, manifest)
    assert capture.project_configuration_selection is not None
    config_paths = {
        path
        for identity in capture.project_configuration_selection.identities
        for path in (
            identity.project_manifest.path,
            identity.checks_contract.path,
            identity.toolchains_catalog.path,
        )
    }
    config_bytes = {path: (root / path).read_bytes() for path in config_paths}
    artifact_hash = digest(artifact)
    original_check = release_readiness_view.check

    def check_then_change_inputs(
        check_root: Path,
        check_manifest: ReleaseManifest,
        today: date | None = None,
    ) -> ReleaseReadinessReport:
        result = original_check(check_root, check_manifest, today)
        for path, contents in config_bytes.items():
            (root / path).write_bytes(contents + b"\n")
        artifact.write_text("changed after readiness evaluation", encoding="utf-8")
        return result

    monkeypatch.setattr(release_readiness_view, "check", check_then_change_inputs)

    receipt = release_readiness_view.capture_release_readiness(root, manifest_path)

    assert not receipt.source_stable
    assert receipt.declared_files_sha256[artifact.relative_to(root).as_posix()] == artifact_hash
    assert digest(artifact) != artifact_hash
    for path, contents in config_bytes.items():
        assert receipt.source_hashes[path] == hashlib.sha256(contents).hexdigest()
        assert digest(root / path) != receipt.source_hashes[path]


def test_artifact_change_during_render_discards_staged_readiness_receipt(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    root, _, _ = parity_workspace(tmp_path)
    manifest_path, artifact = _release(root)
    target = Path("build/release-readiness-view/changed-during-render")
    render = cast(
        Callable[[Path, release_readiness_view.ReleaseReadinessViewReport], str],
        vars(release_readiness_view)["_render"],
    )

    def render_then_change_artifact(
        render_root: Path, report: release_readiness_view.ReleaseReadinessViewReport
    ) -> str:
        html = render(render_root, report)
        artifact.write_text("changed during receipt serialization", encoding="utf-8")
        return html

    monkeypatch.setattr(release_readiness_view, "_render", render_then_change_artifact)
    with pytest.raises(ValueError, match="Release artifact inventory changed during readiness"):
        release_readiness_view.capture_release_readiness(root, manifest_path, target)

    output = root / target
    assert not output.exists()
    assert not tuple(output.parent.glob(f".{output.name}.*"))
