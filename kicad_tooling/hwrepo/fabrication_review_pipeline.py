"""Coordinate one captured fabrication evidence route across enabled reviews."""

from __future__ import annotations

from dataclasses import dataclass
from pathlib import Path
from typing import Literal

from .fabrication_evidence_capture import (
    CapturedFabricationInputs,
    FabricationReviewPaths,
    captured_artifact_hashes,
    require_captured_artifacts_receipted,
    select_fabrication_review_paths,
    verify_fabrication_review_inputs_unchanged,
)
from .project_models import ReleaseExportSettings
from .release_fabrication_copper_models import FabricationCopperReview
from .release_fabrication_copper_review import (
    review_captured_fabrication_copper_connectivity,
    review_fabrication_copper_connectivity,
)
from .release_fabrication_drill_review import (
    review_captured_fabrication_drill_locations,
    review_plated_drill_locations,
)
from .release_fabrication_models import FabricationDrillReview
from .release_report_models import ReleaseExportReport


@dataclass(frozen=True, slots=True)
class FabricationReviewResults:
    """Captured sources and typed reviews for one release export."""

    evidence: CapturedFabricationInputs | None
    drill: FabricationDrillReview | None
    copper: FabricationCopperReview | None
    issues: tuple[str, ...]
    paths: FabricationReviewPaths | None = None
    copper_enabled: bool = False
    drill_enabled: bool = False


def review_fabrication_outputs(
    output: Path,
    *,
    copper_enabled: bool,
    drill_enabled: bool,
    kicad_version: str,
    coordinate_origin: Literal["absolute", "plot"],
    expected_copper_layer_count: int,
    assembly_variant: str | None,
) -> FabricationReviewResults:
    """Capture once, run opted-in reviews from those bytes, and recheck inputs."""
    paths = select_fabrication_review_paths(
        output, copper_enabled=copper_enabled, drill_enabled=drill_enabled
    )
    if paths.d356_path is None:
        return FabricationReviewResults(None, None, None, ())

    evidence: CapturedFabricationInputs | None = None
    issues: list[str] = []
    try:
        evidence = paths.capture()
    except (OSError, ValueError) as exc:
        issues.append(f"Fabrication evidence capture: {exc}")

    drill: FabricationDrillReview | None = None
    if drill_enabled:
        try:
            drill = _review_drill(
                paths,
                evidence,
                enabled=True,
                kicad_version=kicad_version,
                coordinate_origin=coordinate_origin,
                assembly_variant=assembly_variant,
            )
        except (OSError, ValueError) as exc:
            issues.append(f"Fabrication drill review failed: {exc}")
    copper: FabricationCopperReview | None = None
    if copper_enabled:
        try:
            copper = _review_copper(
                paths,
                evidence,
                enabled=True,
                kicad_version=kicad_version,
                coordinate_origin=coordinate_origin,
                expected_copper_layer_count=expected_copper_layer_count,
                assembly_variant=assembly_variant,
            )
        except (OSError, ValueError) as exc:
            issues.append(f"Fabrication copper review failed: {exc}")

    if evidence is not None:
        try:
            verify_fabrication_review_inputs_unchanged(
                output,
                paths,
                evidence,
                copper_enabled=copper_enabled,
                drill_enabled=drill_enabled,
            )
        except (OSError, ValueError) as exc:
            issues.append(f"Fabrication evidence changed during review: {exc}")
    return FabricationReviewResults(
        evidence,
        drill,
        copper,
        tuple(issues),
        paths,
        copper_enabled,
        drill_enabled,
    )


def verify_fabrication_review_results_unchanged(
    output: Path, results: FabricationReviewResults
) -> None:
    """Recheck captured file identity and inventory after receipt hashing."""
    if results.evidence is None or results.paths is None:
        return
    verify_fabrication_review_inputs_unchanged(
        output,
        results.paths,
        results.evidence,
        copper_enabled=results.copper_enabled,
        drill_enabled=results.drill_enabled,
    )


def verify_fabrication_review_receipt(
    output: Path, report: ReleaseExportReport, settings: ReleaseExportSettings
) -> None:
    """Recompute enabled reviews from the exact artifact bytes named by a receipt."""
    paths = select_fabrication_review_paths(
        output,
        copper_enabled=settings.fabrication_copper_review,
        drill_enabled=settings.fabrication_drill_review,
    )
    evidence = None
    if paths.d356_path is not None:
        try:
            evidence = paths.capture()
        except (OSError, ValueError) as exc:
            raise ValueError(f"Release fabrication inputs could not be captured: {exc}") from exc

    hashes = captured_artifact_hashes(output, evidence)
    require_captured_artifacts_receipted(output, evidence, report.artifacts_sha256)
    for name, expected in hashes.items():
        if report.artifacts_sha256.get(name) != expected:
            raise ValueError(f"Missing or changed release export: {name}")

    version = report.commands["version"].stdout.strip()
    if settings.fabrication_drill_review:
        assert evidence is not None
        expected_drill = review_captured_fabrication_drill_locations(
            evidence,
            kicad_version=version,
            coordinate_origin=settings.coordinate_origin,
            assembly_variant=report.assembly_variant,
        )
        if report.fabrication_drill_review != expected_drill:
            raise ValueError("Fabrication drill review differs from the source-bound exports")
    elif report.fabrication_drill_review is not None:
        raise ValueError("Unexpected fabrication drill review without project opt-in")

    if settings.fabrication_copper_review:
        assert evidence is not None
        expected_copper = review_captured_fabrication_copper_connectivity(
            evidence,
            kicad_version=version,
            coordinate_origin=settings.coordinate_origin,
            expected_copper_layer_count=sum(
                layer.endswith(".Cu") for layer in settings.gerber_layers
            ),
            assembly_variant=report.assembly_variant,
        )
        if report.fabrication_copper_review != expected_copper:
            raise ValueError("Fabrication copper review differs from the source-bound exports")
    elif report.fabrication_copper_review is not None:
        raise ValueError("Unexpected fabrication copper review without project opt-in")

    if evidence is not None:
        verify_fabrication_review_inputs_unchanged(
            output,
            paths,
            evidence,
            copper_enabled=settings.fabrication_copper_review,
            drill_enabled=settings.fabrication_drill_review,
        )


def _review_drill(
    paths: FabricationReviewPaths,
    evidence: CapturedFabricationInputs | None,
    *,
    enabled: bool,
    kicad_version: str,
    coordinate_origin: Literal["absolute", "plot"],
    assembly_variant: str | None,
) -> FabricationDrillReview | None:
    if not enabled or paths.d356_path is None:
        return None
    if evidence is not None:
        return review_captured_fabrication_drill_locations(
            evidence,
            kicad_version=kicad_version,
            coordinate_origin=coordinate_origin,
            assembly_variant=assembly_variant,
        )
    return review_plated_drill_locations(
        paths.d356_path,
        paths.drill_paths,
        kicad_version=kicad_version,
        coordinate_origin=coordinate_origin,
        assembly_variant=assembly_variant,
    )


def _review_copper(
    paths: FabricationReviewPaths,
    evidence: CapturedFabricationInputs | None,
    *,
    enabled: bool,
    kicad_version: str,
    coordinate_origin: Literal["absolute", "plot"],
    expected_copper_layer_count: int,
    assembly_variant: str | None,
) -> FabricationCopperReview | None:
    if not enabled or paths.d356_path is None:
        return None
    if evidence is not None:
        return review_captured_fabrication_copper_connectivity(
            evidence,
            kicad_version=kicad_version,
            coordinate_origin=coordinate_origin,
            expected_copper_layer_count=expected_copper_layer_count,
            assembly_variant=assembly_variant,
        )
    return review_fabrication_copper_connectivity(
        paths.gerber_paths,
        paths.d356_path,
        kicad_version=kicad_version,
        coordinate_origin=coordinate_origin,
        expected_copper_layer_count=expected_copper_layer_count,
        assembly_variant=assembly_variant,
    )
