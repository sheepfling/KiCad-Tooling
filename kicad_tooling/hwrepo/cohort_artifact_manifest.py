"""Read an operator-local mapping from opaque cohort IDs to artifact files."""

from pathlib import Path

from pydantic import Field

from .contracts import parse_model_text, read_regular_bytes
from .model_primitives import Identifier, StrictModel


class CohortArtifactManifest(StrictModel):
    """Local paths are never included in the measurement output."""

    sources: dict[Identifier, str]
    exports: dict[Identifier, str] = Field(default_factory=dict)
    native_report: str | None = None


def read_cohort_artifact_manifest(
    path: Path,
) -> tuple[dict[str, Path], dict[str, Path], Path | None]:
    """Resolve relative paths from the manifest directory."""
    content, _ = read_regular_bytes(path, maximum=1024 * 1024)
    manifest = parse_model_text(content.decode("utf-8"), CohortArtifactManifest)
    base = path.absolute().parent
    return (
        {key: base / value for key, value in manifest.sources.items()},
        {key: base / value for key, value in manifest.exports.items()},
        base / manifest.native_report if manifest.native_report is not None else None,
    )
