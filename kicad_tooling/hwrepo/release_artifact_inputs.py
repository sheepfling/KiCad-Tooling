"""Capture the files reachable from a release manifest and its evidence reports."""

from __future__ import annotations

from collections.abc import Mapping
from dataclasses import dataclass
from pathlib import Path
from types import MappingProxyType

from .artifact_access import read_regular_bytes
from .contracts import parse_model_text, repo_path
from .electrical_report_models import ElectricalAnalysisReport
from .evidence import digest, digest_bytes
from .model_primitives import Digest, RepositoryPath
from .native_project_validation_models import ValidationSummary
from .release_contract_models import ReleaseManifest
from .release_report_models import ReleaseExportReport

_MAX_RELEASE_FILES = 5000


@dataclass(frozen=True, slots=True)
class ReleaseArtifactInventoryCapture:
    """Immutable hashes for manifest files and report-declared dependencies."""

    files_sha256: Mapping[RepositoryPath, Digest | None]
    artifact_enumeration_complete: bool
    evidence_references_match: bool
    report_artifact_digests_match: bool | None

    def has_same_snapshot_as(self, other: ReleaseArtifactInventoryCapture) -> bool:
        """Compare both captured files and the completeness claims for that inventory."""
        return (
            dict(self.files_sha256) == dict(other.files_sha256)
            and self.artifact_enumeration_complete == other.artifact_enumeration_complete
            and self.evidence_references_match == other.evidence_references_match
            and self.report_artifact_digests_match == other.report_artifact_digests_match
        )


def capture_release_artifact_inventory(
    root: Path, manifest: ReleaseManifest
) -> ReleaseArtifactInventoryCapture:
    """Enumerate dependencies, parsing each nested report from its captured bytes."""
    root = root.resolve()
    paths: set[RepositoryPath] = {item.path for item in manifest.artifacts}
    captured_report_hashes: dict[RepositoryPath, Digest] = {}
    expected_report_artifact_hashes: dict[RepositoryPath, Digest] = {}
    conflicting_report_artifact_hash = False
    artifact_enumeration_complete = True
    evidence_references_match = True
    if manifest.evidence is not None:
        paths.add(manifest.evidence.portable.path)
        try:
            portable_path = repo_path(root, manifest.evidence.portable.path)
            portable_content, _ = read_regular_bytes(portable_path)
            portable_sha256 = digest_bytes(portable_content)
            captured_report_hashes[manifest.evidence.portable.path] = portable_sha256
            evidence_references_match &= portable_sha256 == manifest.evidence.portable.sha256
        except (OSError, ValueError):
            evidence_references_match = False
        for collection, model in (
            (manifest.evidence.native, ValidationSummary),
            (manifest.evidence.exports, ReleaseExportReport),
            (manifest.evidence.electrical, ElectricalAnalysisReport),
        ):
            for reference in collection.values():
                paths.add(reference.path)
                try:
                    report_path = repo_path(root, reference.path)
                    content, _ = read_regular_bytes(report_path)
                    observed_sha256 = digest_bytes(content)
                    captured_report_hashes[reference.path] = observed_sha256
                    report = parse_model_text(content.decode("utf-8"), model)
                    if observed_sha256 != reference.sha256:
                        evidence_references_match = False
                    for name, expected_sha256 in report.artifacts_sha256.items():
                        artifact_path: RepositoryPath = (
                            Path(reference.path).parent / name
                        ).as_posix()
                        paths.add(artifact_path)
                        previous_sha256 = expected_report_artifact_hashes.get(artifact_path)
                        if previous_sha256 is not None and previous_sha256 != expected_sha256:
                            conflicting_report_artifact_hash = True
                        expected_report_artifact_hashes[artifact_path] = expected_sha256
                except (OSError, TypeError, ValueError):
                    artifact_enumeration_complete = False
                    evidence_references_match = False

    if len(paths) > _MAX_RELEASE_FILES:
        raise ValueError(
            f"Release dependency inventory exceeds the {_MAX_RELEASE_FILES}-file limit"
        )

    result: dict[RepositoryPath, Digest | None] = {}
    for name in sorted(paths):
        if name in captured_report_hashes:
            result[name] = captured_report_hashes[name]
            continue
        try:
            path = repo_path(root, name)
            result[name] = digest(path) if path.is_file() else None
        except (OSError, ValueError):
            result[name] = None
            artifact_enumeration_complete = False
    report_artifact_digests_match: bool | None
    known_artifact_digest_mismatch = conflicting_report_artifact_hash or any(
        result.get(name) != expected_sha256
        for name, expected_sha256 in expected_report_artifact_hashes.items()
    )
    if known_artifact_digest_mismatch:
        report_artifact_digests_match = False
    elif artifact_enumeration_complete:
        report_artifact_digests_match = True
    else:
        report_artifact_digests_match = None
    return ReleaseArtifactInventoryCapture(
        files_sha256=MappingProxyType(result),
        artifact_enumeration_complete=artifact_enumeration_complete,
        evidence_references_match=evidence_references_match,
        report_artifact_digests_match=report_artifact_digests_match,
    )


def require_release_artifact_inventory(capture: ReleaseArtifactInventoryCapture) -> None:
    """Reject incomplete enumeration and mismatched captured evidence separately."""
    if not capture.artifact_enumeration_complete:
        raise ValueError("Release artifact dependencies could not be completely enumerated")
    if not capture.evidence_references_match:
        raise ValueError("Release evidence references do not match their captured report bytes")
    if capture.report_artifact_digests_match is not True:
        raise ValueError("Report-declared artifact digests do not match captured files")
