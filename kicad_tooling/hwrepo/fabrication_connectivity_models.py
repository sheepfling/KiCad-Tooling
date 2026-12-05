"""Project policy and source-bound evidence for fabrication connectivity review."""

from __future__ import annotations

from collections.abc import Mapping
from typing import Annotated, Literal

from pydantic import Field, model_validator

from .model_primitives import Digest, NonEmptyText, RepositoryPath, StrictModel

RasterCheckState = Literal["disabled", "checked", "unavailable"]
RasterDensity = Literal[25, 50, 100]
RasterComparisonDensity = Literal[50, 100]
MaskApertureCoverage = Literal["disabled", "complete", "partial", "unavailable"]
MaskAreaMinimumCoverage = Literal["disabled", "complete", "partial", "unavailable"]
PasteApertureCoverage = Literal["disabled", "complete", "partial", "unavailable"]
PasteAreaMinimumCoverage = Literal["disabled", "complete", "partial", "unavailable"]


class FabricationConnectivityIgnore(StrictModel):
    """One exact analyzer finding a project has reviewed as intentional."""

    fingerprint: Digest
    reason: NonEmptyText


class FabricationPasteApertureMinimum(StrictModel):
    """Project-authored minimum paste area for one exact source pad and layer."""

    reference: NonEmptyText
    pad: NonEmptyText
    layer: Literal["F.Paste", "B.Paste"]
    minimum_area_ratio: Annotated[float, Field(gt=0, allow_inf_nan=False)]


class FabricationMaskApertureMinimum(StrictModel):
    """Project-authored minimum mask-opening area for one exact source pad and layer."""

    reference: NonEmptyText
    pad: NonEmptyText
    layer: Literal["F.Mask", "B.Mask"]
    minimum_area_ratio: Annotated[float, Field(gt=0, allow_inf_nan=False)]


class FabricationConnectivitySettings(StrictModel):
    """Opt-in policy for comparing supported Gerber output with IPC-D-356."""

    mode: Literal["review", "block"] = "review"
    pixel_density: RasterDensity = 50
    check_raster_phase_stability: bool = True
    check_raster_resolution_stability: bool = False
    check_solder_mask_aperture_coverage: bool = False
    check_solder_paste_aperture_coverage: bool = False
    mask_aperture_minimums: tuple[FabricationMaskApertureMinimum, ...] = ()
    paste_aperture_minimums: tuple[FabricationPasteApertureMinimum, ...] = ()
    ignores: tuple[FabricationConnectivityIgnore, ...] = ()

    @model_validator(mode="after")
    def validate_policy(self) -> FabricationConnectivitySettings:
        fingerprints = tuple(item.fingerprint for item in self.ignores)
        if len(set(fingerprints)) != len(fingerprints):
            raise ValueError("fabrication connectivity ignore fingerprints must be unique")
        minimum_keys = tuple(
            (item.reference.casefold(), item.pad.casefold(), item.layer.casefold())
            for item in self.paste_aperture_minimums
        )
        if len(set(minimum_keys)) != len(minimum_keys):
            raise ValueError("paste aperture minimums must identify unique source pads and layers")
        if self.paste_aperture_minimums and not self.check_solder_paste_aperture_coverage:
            raise ValueError("paste aperture minimums require solder-paste aperture coverage")
        mask_minimum_keys = tuple(
            (item.reference.casefold(), item.pad.casefold(), item.layer.casefold())
            for item in self.mask_aperture_minimums
        )
        if len(set(mask_minimum_keys)) != len(mask_minimum_keys):
            raise ValueError("mask aperture minimums must identify unique source pads and layers")
        if self.mask_aperture_minimums and not self.check_solder_mask_aperture_coverage:
            raise ValueError("mask aperture minimums require solder-mask aperture coverage")
        return self


class FabricationConnectivityDrillEvidence(StrictModel):
    """Physical geometry for an Excellon hit with no source pad/via owner."""

    plating: Literal["plated", "nonplated"]
    start_mm: tuple[float, float]
    end_mm: tuple[float, float] | None = None
    diameter_mm: float
    multiplicity: Annotated[int, Field(ge=1)]


class FabricationConnectivityLandCoverageEvidence(StrictModel):
    """Source geometry details for a contact outside flash-matcher coverage."""

    reason: Literal[
        "custom_padstack",
        "unsupported_chamfered_pad",
        "chamfered_outline_mismatch",
        "unsupported_pad_shape",
        "unsupported_roundrect_ratio",
        "missing_dimensions",
        "circular_dimensions_mismatch",
        "unsupported_rotation",
    ]
    pad_shape: NonEmptyText | None
    contact_layer: Literal["top", "bottom", "through"]
    size_x_nm: Annotated[int, Field(ge=1)] | None
    size_y_nm: Annotated[int, Field(ge=1)] | None
    rotation_mdeg: Annotated[int, Field(ge=0, lt=180_000)]


class FabricationConnectivityPasteAreaEvidence(StrictModel):
    """Measured Gerber opening area compared with a project-authored minimum."""

    layer: Literal["F.Paste", "B.Paste"]
    source_shape: NonEmptyText
    source_area_mm2: Annotated[float, Field(gt=0, allow_inf_nan=False)]
    aperture_area_mm2: Annotated[float, Field(ge=0, allow_inf_nan=False)]
    observed_area_ratio: Annotated[float, Field(ge=0, allow_inf_nan=False)]
    minimum_area_ratio: Annotated[float, Field(gt=0, allow_inf_nan=False)]


class FabricationConnectivityMaskAreaEvidence(StrictModel):
    """Measured Gerber opening area compared with a project-authored minimum."""

    layer: Literal["F.Mask", "B.Mask"]
    source_shape: NonEmptyText
    source_area_mm2: Annotated[float, Field(gt=0, allow_inf_nan=False)]
    aperture_area_mm2: Annotated[float, Field(ge=0, allow_inf_nan=False)]
    observed_area_ratio: Annotated[float, Field(ge=0, allow_inf_nan=False)]
    minimum_area_ratio: Annotated[float, Field(gt=0, allow_inf_nan=False)]


class FabricationConnectivityFinding(StrictModel):
    """A source- and artifact-local connectivity observation."""

    code: Literal[
        "OPEN",
        "SHORT",
        "NO_COPPER",
        "NO_DRILL",
        "UNBOUND_DRILL_HIT",
        "LAYER_COPPER_MISSING",
        "SOURCE_LAND_FLASH_MISSING",
        "SOURCE_MASK_APERTURE_MISSING",
        "SOURCE_MASK_APERTURE_BELOW_MINIMUM_AREA",
        "SOURCE_PASTE_APERTURE_MISSING",
        "SOURCE_PASTE_APERTURE_BELOW_MINIMUM_AREA",
        "SOURCE_LAND_GEOMETRY_UNREVIEWED",
        "RASTER_SENSITIVE",
        "RASTER_RESOLUTION_SENSITIVE",
    ]
    fingerprint: Digest
    net: NonEmptyText | None = None
    contacts: tuple[NonEmptyText, ...] = ()
    location_mm: tuple[float, float] | None = None
    drill_evidence: FabricationConnectivityDrillEvidence | None = None
    land_coverage_evidence: FabricationConnectivityLandCoverageEvidence | None = None
    mask_area_evidence: FabricationConnectivityMaskAreaEvidence | None = None
    paste_area_evidence: FabricationConnectivityPasteAreaEvidence | None = None
    raster_phase: Literal["x_half", "y_half", "xy_half"] | None = None
    raster_density: RasterComparisonDensity | None = None
    missing_layers: tuple[NonEmptyText, ...] = ()

    @model_validator(mode="after")
    def drill_evidence_matches_code(self) -> FabricationConnectivityFinding:
        if (self.code == "UNBOUND_DRILL_HIT") != (self.drill_evidence is not None):
            raise ValueError("unbound drill findings require exactly one drill evidence record")
        if (self.code == "RASTER_SENSITIVE") != (self.raster_phase is not None):
            raise ValueError("raster-sensitive findings require exactly one raster phase")
        if (self.code == "RASTER_RESOLUTION_SENSITIVE") != (self.raster_density is not None):
            raise ValueError("resolution-sensitive findings require exactly one raster density")
        if (self.code == "SOURCE_LAND_GEOMETRY_UNREVIEWED") != (
            self.land_coverage_evidence is not None
        ):
            raise ValueError(
                "unreviewed land-geometry findings require exactly one coverage record"
            )
        if (self.code == "SOURCE_PASTE_APERTURE_BELOW_MINIMUM_AREA") != (
            self.paste_area_evidence is not None
        ):
            raise ValueError(
                "undersized paste-aperture findings require exactly one area evidence record"
            )
        if self.paste_area_evidence is not None and (
            self.paste_area_evidence.observed_area_ratio
            >= self.paste_area_evidence.minimum_area_ratio
        ):
            raise ValueError("undersized paste-aperture evidence must be below its minimum")
        if (self.code == "SOURCE_MASK_APERTURE_BELOW_MINIMUM_AREA") != (
            self.mask_area_evidence is not None
        ):
            raise ValueError(
                "undersized mask-aperture findings require exactly one area evidence record"
            )
        if self.mask_area_evidence is not None and (
            self.mask_area_evidence.observed_area_ratio
            >= self.mask_area_evidence.minimum_area_ratio
        ):
            raise ValueError("undersized mask-aperture evidence must be below its minimum")
        if (
            self.code
            in {
                "LAYER_COPPER_MISSING",
                "SOURCE_LAND_FLASH_MISSING",
                "SOURCE_MASK_APERTURE_MISSING",
                "SOURCE_PASTE_APERTURE_MISSING",
            }
        ) != bool(self.missing_layers):
            raise ValueError("layer-coverage findings require at least one missing layer")
        if len(set(self.missing_layers)) != len(self.missing_layers):
            raise ValueError("copper-layer findings cannot repeat a missing layer")
        return self


class FabricationConnectivitySummary(StrictModel):
    """Reproducible result whose input files are bound by SHA-256."""

    schema_version: Literal["8", "9", "10", "11", "12"] = "12"
    analyzer_version: Literal[
        "43",
        "44",
        "45",
        "46",
        "47",
        "48",
        "49",
        "50",
        "51",
        "52",
        "53",
        "54",
        "55",
        "58",
        "59",
        "60",
        "61",
        "62",
        "63",
        "64",
        "65",
        "66",
        "67",
        "68",
        "69",
        "70",
        "71",
        "72",
    ] = "72"
    status: Literal["PASS", "REVIEW", "FAIL", "UNSUPPORTED"]
    board_sha256: Digest
    artifact_sha256: Mapping[RepositoryPath, Digest]
    pixel_density: RasterDensity
    raster_phase_check: RasterCheckState = "unavailable"
    raster_resolution_check: RasterCheckState = "disabled"
    solder_mask_aperture_coverage: MaskApertureCoverage = "disabled"
    solder_mask_apertures_checked: Annotated[int, Field(ge=0)] = 0
    solder_mask_apertures_unreviewed: Annotated[int, Field(ge=0)] = 0
    mask_aperture_minimum_coverage: MaskAreaMinimumCoverage = "disabled"
    mask_aperture_minimums_declared: Annotated[int, Field(ge=0)] = 0
    mask_aperture_minimums_checked: Annotated[int, Field(ge=0)] = 0
    mask_aperture_minimums_unreviewed: Annotated[int, Field(ge=0)] = 0
    solder_paste_aperture_coverage: PasteApertureCoverage = "disabled"
    solder_paste_apertures_checked: Annotated[int, Field(ge=0)] = 0
    solder_paste_apertures_unreviewed: Annotated[int, Field(ge=0)] = 0
    paste_aperture_minimum_coverage: PasteAreaMinimumCoverage = "disabled"
    paste_aperture_minimums_declared: Annotated[int, Field(ge=0)] = 0
    paste_aperture_minimums_checked: Annotated[int, Field(ge=0)] = 0
    paste_aperture_minimums_unreviewed: Annotated[int, Field(ge=0)] = 0
    findings: tuple[FabricationConnectivityFinding, ...] = ()
    ignored_findings: tuple[FabricationConnectivityFinding, ...] = ()
    stale_ignore_fingerprints: tuple[Digest, ...] = ()
    unsupported_reasons: tuple[NonEmptyText, ...] = ()

    @model_validator(mode="after")
    def normalize_evidence(self) -> FabricationConnectivitySummary:
        artifacts = dict(sorted(self.artifact_sha256.items()))
        object.__setattr__(self, "artifact_sha256", artifacts)
        object.__setattr__(
            self, "findings", tuple(sorted(self.findings, key=lambda x: x.fingerprint))
        )
        object.__setattr__(
            self,
            "ignored_findings",
            tuple(sorted(self.ignored_findings, key=lambda x: x.fingerprint)),
        )
        object.__setattr__(
            self, "stale_ignore_fingerprints", tuple(sorted(self.stale_ignore_fingerprints))
        )
        if self.solder_mask_aperture_coverage == "disabled" and (
            self.solder_mask_apertures_checked or self.solder_mask_apertures_unreviewed
        ):
            raise ValueError("disabled solder-mask checks cannot report coverage counts")
        if (
            self.solder_mask_aperture_coverage == "complete"
            and self.solder_mask_apertures_unreviewed
        ):
            raise ValueError("complete solder-mask coverage cannot have unreviewed pads")
        if (
            self.solder_mask_aperture_coverage == "partial"
            and not self.solder_mask_apertures_unreviewed
        ):
            raise ValueError("partial solder-mask coverage requires unreviewed pads")
        if self.mask_aperture_minimum_coverage == "disabled" and (
            self.mask_aperture_minimums_declared
            or self.mask_aperture_minimums_checked
            or self.mask_aperture_minimums_unreviewed
        ):
            raise ValueError("disabled mask-area checks cannot report requirement counts")
        if self.mask_aperture_minimum_coverage == "complete" and (
            self.mask_aperture_minimums_checked != self.mask_aperture_minimums_declared
            or self.mask_aperture_minimums_unreviewed
        ):
            raise ValueError("complete mask-area coverage must check every declared minimum")
        if self.mask_aperture_minimum_coverage == "partial" and (
            not self.mask_aperture_minimums_unreviewed
            or self.mask_aperture_minimums_checked + self.mask_aperture_minimums_unreviewed
            != self.mask_aperture_minimums_declared
        ):
            raise ValueError("partial mask-area coverage must account for every minimum")
        if self.mask_aperture_minimum_coverage == "unavailable" and (
            self.mask_aperture_minimums_checked
            or self.mask_aperture_minimums_unreviewed != self.mask_aperture_minimums_declared
        ):
            raise ValueError("unavailable mask-area coverage leaves every minimum unreviewed")
        if self.solder_paste_aperture_coverage == "disabled" and (
            self.solder_paste_apertures_checked or self.solder_paste_apertures_unreviewed
        ):
            raise ValueError("disabled solder-paste checks cannot report coverage counts")
        if (
            self.solder_paste_aperture_coverage == "complete"
            and self.solder_paste_apertures_unreviewed
        ):
            raise ValueError("complete solder-paste coverage cannot have unreviewed pads")
        if (
            self.solder_paste_aperture_coverage == "partial"
            and not self.solder_paste_apertures_unreviewed
        ):
            raise ValueError("partial solder-paste coverage requires unreviewed pads")
        if self.paste_aperture_minimum_coverage == "disabled" and (
            self.paste_aperture_minimums_declared
            or self.paste_aperture_minimums_checked
            or self.paste_aperture_minimums_unreviewed
        ):
            raise ValueError("disabled paste-area checks cannot report requirement counts")
        if self.paste_aperture_minimum_coverage == "complete" and (
            self.paste_aperture_minimums_checked != self.paste_aperture_minimums_declared
            or self.paste_aperture_minimums_unreviewed
        ):
            raise ValueError("complete paste-area coverage must check every declared minimum")
        if self.paste_aperture_minimum_coverage == "partial" and (
            not self.paste_aperture_minimums_unreviewed
            or self.paste_aperture_minimums_checked + self.paste_aperture_minimums_unreviewed
            != self.paste_aperture_minimums_declared
        ):
            raise ValueError("partial paste-area coverage must account for every minimum")
        if self.paste_aperture_minimum_coverage == "unavailable" and (
            self.paste_aperture_minimums_checked
            or self.paste_aperture_minimums_unreviewed != self.paste_aperture_minimums_declared
        ):
            raise ValueError("unavailable paste-area coverage leaves every minimum unreviewed")
        return self
