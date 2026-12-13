"""Typed receipts emitted by native fabrication review fixture lanes."""

from __future__ import annotations

from collections.abc import Mapping
from typing import Literal

from pydantic import model_validator

from .hwrepo.model_primitives import Digest, NonEmptyText, RepositoryPath, StrictModel
from .hwrepo.release_fabrication_copper_models import FabricationCopperReview
from .hwrepo.release_fabrication_models import FabricationDrillReview

CopperGerberMutation = Literal[
    "missing_pad",
    "open",
    "bridge",
    "partial_via_span",
    "zone_open",
    "zone_short",
    "curved_zone_contour",
    "curved_zone_hole_contour",
    "thermal_zone_region_removed",
    "zone_hole_filled",
    "multiple_zone_holes_filled",
    "multiple_signal_cutout_removed",
    "multiple_signal_b_cutout_removed",
]
ArtifactDigests = Mapping[RepositoryPath, Digest]


class NativeFabricationCopperReceipt(StrictModel):
    """Serialized native controls, fault cases, and source identity for copper review."""

    schema_version: Literal["7"]
    status: Literal["PASS"]
    fixture: NonEmptyText
    fixture_sha256: Digest
    via_fixture: NonEmptyText
    via_fixture_sha256: Digest
    zone_fixture: NonEmptyText
    zone_fixture_sha256: Digest
    thermal_zone_fixture: NonEmptyText
    thermal_zone_fixture_sha256: Digest
    zone_hole_fixture: NonEmptyText
    zone_hole_fixture_sha256: Digest
    multiple_zone_holes_fixture: NonEmptyText
    multiple_zone_holes_fixture_sha256: Digest
    kicad_version: NonEmptyText
    image: NonEmptyText
    native_artifacts_sha256: ArtifactDigests
    native_via_artifacts_sha256: ArtifactDigests
    native_zone_artifacts_sha256: ArtifactDigests
    native_thermal_zone_artifacts_sha256: ArtifactDigests
    native_zone_hole_artifacts_sha256: ArtifactDigests
    native_multiple_zone_holes_artifacts_sha256: ArtifactDigests
    reference_d356_sha256: Digest
    via_d356_sha256: Digest
    zone_d356_sha256: Digest
    thermal_zone_d356_sha256: Digest
    zone_hole_d356_sha256: Digest
    multiple_zone_holes_d356_sha256: Digest
    source_gerber_sha256: ArtifactDigests
    mutated_gerber_sha256: Mapping[CopperGerberMutation, Digest]
    faults_keep_reference_unchanged: Literal[True]
    repeatable: Literal[True]
    source_unchanged: bool
    control: FabricationCopperReview
    via_control: FabricationCopperReview
    zone_control: FabricationCopperReview
    curved_zone_control: FabricationCopperReview
    thermal_zone_control: FabricationCopperReview
    thermal_zone_region_removed_fault: FabricationCopperReview
    zone_hole_control: FabricationCopperReview
    curved_zone_hole_control: FabricationCopperReview
    multiple_zone_holes_control: FabricationCopperReview
    missing_pad_fault: FabricationCopperReview
    open_fault: FabricationCopperReview
    bridge_fault: FabricationCopperReview
    partial_via_fault: FabricationCopperReview
    zone_open_fault: FabricationCopperReview
    zone_short_fault: FabricationCopperReview
    zone_hole_filled_fault: FabricationCopperReview
    multiple_zone_holes_filled_fault: FabricationCopperReview
    multiple_signal_cutout_removed_fault: FabricationCopperReview
    multiple_signal_b_cutout_removed_fault: FabricationCopperReview

    @model_validator(mode="after")
    def mutation_inventory_is_complete(self) -> NativeFabricationCopperReceipt:
        expected = {
            "missing_pad",
            "open",
            "bridge",
            "partial_via_span",
            "zone_open",
            "zone_short",
            "curved_zone_contour",
            "curved_zone_hole_contour",
            "thermal_zone_region_removed",
            "zone_hole_filled",
            "multiple_zone_holes_filled",
            "multiple_signal_cutout_removed",
            "multiple_signal_b_cutout_removed",
        }
        if set(self.mutated_gerber_sha256) != expected:
            raise ValueError("Copper receipt must identify every reviewed Gerber mutation")
        return self


class NativeFabricationCopperArcReceipt(StrictModel):
    """Serialized exact-native control and output-only circular-stroke fault."""

    schema_version: Literal["1"]
    status: Literal["PASS"]
    fixture: NonEmptyText
    fixture_sha256: Digest
    kicad_version: NonEmptyText
    image: NonEmptyText
    native_artifacts_sha256: ArtifactDigests
    reference_d356_sha256: Digest
    source_gerber_sha256: ArtifactDigests
    mutated_gerber_sha256: Digest
    source_unchanged: Literal[True]
    repeatable: Literal[True]
    control: FabricationCopperReview
    arc_removed_fault: FabricationCopperReview


class NativeFabricationCopperPadFlashReceipt(StrictModel):
    """Serialized exact-native control and output-only pad-flash fault."""

    schema_version: Literal["1"]
    status: Literal["PASS"]
    fixture: NonEmptyText
    fixture_sha256: Digest
    kicad_version: NonEmptyText
    image: NonEmptyText
    native_artifacts_sha256: ArtifactDigests
    reference_d356_sha256: Digest
    source_gerber_sha256: ArtifactDigests
    mutated_gerber_sha256: Digest
    source_unchanged: Literal[True]
    repeatable: Literal[True]
    control: FabricationCopperReview
    missing_pad_fault: FabricationCopperReview


class NativeFabricationCopperRectPadReceipt(NativeFabricationCopperPadFlashReceipt):
    """Serialized exact-native control and output-only rectangular-pad fault."""


class NativeFabricationCopperObroundPadReceipt(NativeFabricationCopperPadFlashReceipt):
    """Serialized exact-native control and output-only obround-pad fault."""


class NativeFabricationCopperRoundRectPadReceipt(NativeFabricationCopperPadFlashReceipt):
    """Serialized exact-native control and output-only rounded-rectangle-pad fault."""


class NativeFabricationDrillReceipt(StrictModel):
    """Serialized native controls and fault cases for plated and NPTH drill review."""

    schema_version: Literal["4"]
    status: Literal["PASS"]
    fixture: NonEmptyText
    kicad_version: NonEmptyText
    image: NonEmptyText
    fixture_sha256: Digest
    native_artifacts_sha256: ArtifactDigests
    repeatable: Literal[True]
    control: FabricationDrillReview
    plated_fault: FabricationDrillReview
    unplated_fault: FabricationDrillReview
    unexpected_plated_fault: FabricationDrillReview
    unexpected_unplated_fault: FabricationDrillReview
    plated_size_fault: FabricationDrillReview
    unplated_size_fault: FabricationDrillReview
    mirrored_fault: FabricationDrillReview
