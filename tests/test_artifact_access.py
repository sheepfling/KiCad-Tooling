"""Generated artifact path policy and stable digest capture behavior."""

from __future__ import annotations

import hashlib
from pathlib import Path

import pytest

from kicad_tooling.hwrepo.artifact_access import capture_artifact_digest


def test_capture_artifact_digest_returns_portable_identity(tmp_path: Path) -> None:
    artifact = tmp_path / "build" / "demo" / "receipt" / "index.html"
    content = b"<main>review</main>\n"
    artifact.parent.mkdir(parents=True)
    artifact.write_bytes(content)

    captured = capture_artifact_digest(tmp_path, artifact)

    assert captured.repository_path == "build/demo/receipt/index.html"
    assert captured.sha256 == hashlib.sha256(content).hexdigest()
    assert captured.size_bytes == len(content)


def test_capture_artifact_digest_rejects_project_source(tmp_path: Path) -> None:
    source = tmp_path / "projects" / "demo" / "project.json"
    source.parent.mkdir(parents=True)
    source.write_text("{}", encoding="utf-8")

    with pytest.raises(ValueError, match="build/"):
        capture_artifact_digest(tmp_path, source)


def test_capture_artifact_digest_rejects_external_and_symlink_paths(tmp_path: Path) -> None:
    build = tmp_path / "build" / "demo"
    build.mkdir(parents=True)
    external = tmp_path.parent / "outside-artifact.txt"
    external.write_text("outside", encoding="utf-8")
    link = build / "linked.txt"
    link.symlink_to(external)

    with pytest.raises(ValueError, match="inside this project checkout"):
        capture_artifact_digest(tmp_path, external)
    with pytest.raises(ValueError, match="Linked repository path|regular file"):
        capture_artifact_digest(tmp_path, link)
