"""Shared native-lane helpers for the bounded Gerber copper review."""

from __future__ import annotations

from pathlib import Path

from .ci_hosted_fabrication_support import normalized_fabrication_artifact_hashes
from .hwrepo.release_fabrication_copper_models import FabricationCopperReview
from .hwrepo.release_fabrication_copper_review import review_fabrication_copper_connectivity


def review_copper_outputs(
    gerbers: tuple[Path, ...], d356: Path, kicad_version: str
) -> FabricationCopperReview:
    """Review one selected native Gerber and IPC-D-356 export set."""
    return review_fabrication_copper_connectivity(
        gerbers,
        d356,
        kicad_version=kicad_version,
        coordinate_origin="absolute",
        expected_copper_layer_count=2,
    )


def review_artifact_hashes(directory: Path) -> dict[str, str]:
    """Hash exactly two copper Gerbers and their IPC-D-356 companion."""
    paths = (*directory.glob("*.gbr"), directory / "board.d356")
    if not (directory / "board.d356").is_file() or len(tuple(directory.glob("*.gbr"))) != 2:
        raise ValueError("Native copper lane needs two Gerbers and one IPC-D-356 file")
    return normalized_fabrication_artifact_hashes(paths)


def replace_gerber(
    gerbers: tuple[Path, ...], original: Path, replacement: Path
) -> tuple[Path, ...]:
    """Substitute one disposable output while preserving all companion paths."""
    return tuple(replacement if path == original else path for path in gerbers)


def require_finding(report: FabricationCopperReview, code: str) -> None:
    """Require a native mutation to produce its expected review finding."""
    if report.status != "REVIEW" or code not in {finding.code for finding in report.findings}:
        raise ValueError(f"Native copper fault did not report {code}: {report.findings}")
