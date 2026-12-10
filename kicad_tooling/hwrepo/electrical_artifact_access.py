"""Read electrical receipt artifacts once and bind values to those exact bytes."""

from __future__ import annotations

from dataclasses import dataclass
from pathlib import Path
from typing import Generic, TypeVar

from pydantic import BaseModel

from .contracts import parse_model_text, read_regular_bytes, repo_path
from .electrical_report_models import ElectricalAnalysisReport
from .evidence import digest, digest_bytes
from .model_primitives import Digest, RepositoryPath

ModelT = TypeVar("ModelT", bound=BaseModel)


@dataclass(frozen=True, slots=True)
class ElectricalArtifactReference:
    """One artifact path and its expected digest from an analysis receipt."""

    path: Path
    sha256: Digest


@dataclass(frozen=True, slots=True)
class ElectricalArtifactBytes:
    """Stable artifact bytes paired with their verified receipt digest."""

    path: Path
    sha256: Digest
    content: bytes


@dataclass(frozen=True, slots=True)
class ElectricalArtifactModel(Generic[ModelT]):
    """A typed artifact model and digest derived from the same captured bytes."""

    path: Path
    sha256: Digest
    model: ModelT


def source_receipt(root: Path, path: Path) -> Path:
    """Require an existing electrical receipt under this repository's build tree."""
    root = root.resolve()
    requested = path if path.is_absolute() else root / path
    directory = requested.parent if requested.name == "electrical.json" else requested
    try:
        relative = directory.relative_to(root)
    except ValueError as exc:
        raise ValueError(
            "Electrical charts require a receipt under this repository's build/"
        ) from exc
    if not relative.parts or relative.parts[0] != "build":
        raise ValueError("Electrical charts require a receipt under this repository's build/")
    directory = repo_path(root, relative.as_posix())
    report = repo_path(root, (relative / "electrical.json").as_posix())
    if not directory.is_dir() or not report.is_file():
        raise ValueError(f"No electrical analysis receipt at {directory}")
    return directory


def require_electrical_report_directory(
    root: Path,
    directory: Path,
    report: ElectricalAnalysisReport,
) -> None:
    """Require a report to name this receipt inside the current checkout."""
    root = root.resolve()
    try:
        checked_directory = directory.resolve().relative_to(root)
        actual = repo_path(root, checked_directory.as_posix())
        if report.repository_receipt_directory is not None:
            recorded = repo_path(root, report.repository_receipt_directory)
        elif report.run_directory:
            run_directory = Path(report.run_directory)
            recorded = (
                run_directory
                if run_directory.is_absolute()
                else repo_path(root, report.run_directory)
            )
        else:
            raise ValueError("Electrical report has no receipt directory")
    except (OSError, ValueError) as exc:
        raise ValueError("Electrical report points to a different receipt directory") from exc
    if recorded.resolve() != actual.resolve():
        raise ValueError("Electrical report points to a different receipt directory")


def artifact_reference(
    directory: Path, report: ElectricalAnalysisReport, name: RepositoryPath
) -> ElectricalArtifactReference:
    """Select only an artifact that the analysis report explicitly hashes."""
    expected = report.artifacts_sha256.get(name)
    if expected is None:
        raise ValueError(f"Analysis did not record {name}; refusing unbound chart input")
    return ElectricalArtifactReference(path=repo_path(directory, name), sha256=expected)


def verify_electrical_artifact_inventory(directory: Path, report: ElectricalAnalysisReport) -> None:
    """Verify every report-listed artifact against its retained digest."""
    for name, expected in report.artifacts_sha256.items():
        if digest(repo_path(directory, name)) != expected:
            raise ValueError(f"Missing or changed electrical artifact: {name}")


def checked_artifact_digest(
    directory: Path, report: ElectricalAnalysisReport, name: RepositoryPath
) -> Digest:
    """Verify a retained artifact and return the digest observed in that read."""
    reference = artifact_reference(directory, report, name)
    try:
        observed = digest(reference.path)
    except (OSError, ValueError) as exc:
        raise ValueError(f"Retained analysis artifact changed or is missing: {name}") from exc
    if observed != reference.sha256:
        raise ValueError(f"Retained analysis artifact changed or is missing: {name}")
    return observed


def checked_artifact(
    directory: Path, report: ElectricalAnalysisReport, name: RepositoryPath
) -> Path:
    """Return a path only when its current digest matches the analysis receipt."""
    reference = artifact_reference(directory, report, name)
    checked_artifact_digest(directory, report, name)
    return reference.path


def read_verified_electrical_artifact(
    path: Path, expected: Digest, *, name: str | None = None
) -> ElectricalArtifactBytes:
    """Capture stable artifact bytes and verify their hash in the same operation."""
    label = name or path.as_posix()
    try:
        content = read_regular_bytes(path).content
    except (OSError, ValueError) as exc:
        raise ValueError(f"Retained analysis artifact changed or is missing: {label}") from exc
    observed = digest_bytes(content)
    if observed != expected:
        raise ValueError(f"Retained analysis artifact changed or is missing: {label}")
    return ElectricalArtifactBytes(path=path, sha256=observed, content=content)


def read_electrical_artifact(
    directory: Path, report: ElectricalAnalysisReport, name: RepositoryPath
) -> ElectricalArtifactBytes:
    """Read one report-bound electrical artifact as stable, hash-verified bytes."""
    reference = artifact_reference(directory, report, name)
    return read_verified_electrical_artifact(reference.path, reference.sha256, name=name)


def read_verified_electrical_model(
    path: Path, expected: Digest, model: type[ModelT], *, name: str | None = None
) -> ElectricalArtifactModel[ModelT]:
    """Parse a Pydantic model from the same verified bytes used for its digest."""
    captured = read_verified_electrical_artifact(path, expected, name=name)
    try:
        parsed = parse_model_text(captured.content.decode("utf-8"), model)
    except (UnicodeError, ValueError) as exc:
        raise ValueError(f"{path}: {exc}") from exc
    return ElectricalArtifactModel(path=path, sha256=captured.sha256, model=parsed)


def read_electrical_artifact_model(
    directory: Path,
    report: ElectricalAnalysisReport,
    name: RepositoryPath,
    model: type[ModelT],
) -> ElectricalArtifactModel[ModelT]:
    """Read and validate one report-bound model artifact from one stable capture."""
    reference = artifact_reference(directory, report, name)
    return read_verified_electrical_model(reference.path, reference.sha256, model, name=name)
