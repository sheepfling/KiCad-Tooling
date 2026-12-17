"""Typed source-bound models for PCB track-width contracts and reports."""

from __future__ import annotations

from typing import Annotated, Literal

from pydantic import Field, StringConstraints, model_validator

from .model_primitives import (
    Digest,
    Identifier,
    NetName,
    NonEmptyText,
    NonNegativeCount,
    PositiveCount,
    RepositoryPath,
    StrictModel,
)
from .pcb_copper_stack_models import is_canonical_copper_layer
from .pcb_track_cross_section import PcbTrackCrossSectionScreen
from .pcb_track_current_screen import PcbTrackCurrentScreen


class PcbTrackWidthRequirement(StrictModel):
    """Project-authored minimum width screen for an exact net or all tracks (`*`)."""

    id: Identifier
    basis: NonEmptyText
    net: NetName
    minimum_width_um: PositiveCount
    current_screen: PcbTrackCurrentScreen | None = None
    cross_section_screen: PcbTrackCrossSectionScreen | None = None
    maximum_width_loss_nm: NonNegativeCount | None = None
    width_loss_basis: NonEmptyText | None = None
    copper_layers: Annotated[tuple[NonEmptyText, ...], Field(min_length=1)] | None = None
    maximum_width_um: PositiveCount | None = None
    maximum_width_gain_nm: NonNegativeCount | None = None
    width_gain_basis: NonEmptyText | None = None
    geometry_kind: Literal["segment", "arc"] | None = None

    @property
    def effective_minimum_width_um(self) -> int:
        """Apply the more restrictive fabrication or reviewed current width."""
        return max(
            self.minimum_width_um,
            self.current_screen.required_width_um if self.current_screen else 0,
            self.cross_section_screen.required_finished_width_um
            if self.cross_section_screen
            else 0,
        )

    @model_validator(mode="after")
    def reviewed_width_loss(self) -> PcbTrackWidthRequirement:
        if self.current_screen is not None and self.cross_section_screen is not None:
            raise ValueError("Choose one current-width model per requirement")
        if self.net == "*" and (
            self.current_screen is not None or self.cross_section_screen is not None
        ):
            raise ValueError("Current screening requires an exact net")
        if (self.maximum_width_loss_nm is None) != (self.width_loss_basis is None):
            raise ValueError("Track width loss requires both a bound and a reviewed basis")
        if (self.maximum_width_gain_nm is None) != (self.width_gain_basis is None):
            raise ValueError("Track width gain requires both a bound and a reviewed basis")
        if self.maximum_width_gain_nm is not None and self.maximum_width_um is None:
            raise ValueError("Track width gain requires a maximum width")
        if (
            self.maximum_width_um is not None
            and self.maximum_width_um < self.effective_minimum_width_um
        ):
            raise ValueError("Maximum track width must be at least the minimum width")
        if self.maximum_width_um is not None and (
            (self.maximum_width_loss_nm or 0) + (self.maximum_width_gain_nm or 0)
            > (self.maximum_width_um - self.effective_minimum_width_um) * 1000
        ):
            raise ValueError("Fabrication width variation exceeds the allowed track width range")
        if self.copper_layers is not None and (
            len(set(self.copper_layers)) != len(self.copper_layers)
            or not all(is_canonical_copper_layer(layer) for layer in self.copper_layers)
        ):
            raise ValueError("Track width layers must be distinct canonical copper layers")
        return self


class PcbTrackWidthMap(StrictModel):
    """Per-project track-width screens; values are not generic ampacity ratings."""

    schema_version: Literal["1"] = "1"
    basis: NonEmptyText
    requirements: Annotated[tuple[PcbTrackWidthRequirement, ...], Field(min_length=1)]

    @model_validator(mode="after")
    def unique_net_requirements(self) -> PcbTrackWidthMap:
        if len({item.id.casefold() for item in self.requirements}) != len(self.requirements):
            raise ValueError("PCB track-width requirement IDs must be unique")
        scopes = [item.net.casefold() for item in self.requirements]
        if "*" in scopes and len(scopes) != 1:
            raise ValueError(
                "The board-wide '*' track-width scope cannot be combined with net scopes"
            )
        for index, item in enumerate(self.requirements):
            for other in self.requirements[index + 1 :]:
                if (
                    item.net.casefold() == other.net.casefold()
                    and (
                        item.copper_layers is None
                        or other.copper_layers is None
                        or set(item.copper_layers).intersection(other.copper_layers)
                    )
                    and (
                        item.geometry_kind is None
                        or other.geometry_kind is None
                        or item.geometry_kind == other.geometry_kind
                    )
                ):
                    raise ValueError("PCB track-width scopes must not overlap")
        return self


class PcbTrackWidthMinimumMap(StrictModel):
    """Board-wide minimum width that the native KiCad setting must enforce."""

    schema_version: Literal["1"] = "1"
    basis: NonEmptyText
    minimum_track_width_nm: PositiveCount


class PcbTrackWidthMeasurement(StrictModel):
    """Exact native track segment width compared with a project-authored screen."""

    track_uuid: Annotated[
        str,
        StringConstraints(
            pattern=r"^[0-9a-fA-F]{8}-[0-9a-fA-F]{4}-[0-9a-fA-F]{4}-[0-9a-fA-F]{4}-[0-9a-fA-F]{12}$"
        ),
    ]
    layer: NonEmptyText
    width_nm: PositiveCount
    minimum_width_um: PositiveCount
    start_nm: tuple[int, int]
    end_nm: tuple[int, int]
    below_minimum: bool
    maximum_width_loss_nm: NonNegativeCount = 0
    maximum_width_um: PositiveCount | None = None
    maximum_width_gain_nm: NonNegativeCount = 0
    above_maximum: bool = False
    geometry_kind: Literal["segment", "arc"] | None = None
    arc_mid_nm: tuple[int, int] | None = None
    arc_length_nm: PositiveCount | None = None
    net: NetName | None = None

    @property
    def finished_minimum_width_nm(self) -> int:
        """A physical width cannot fall below zero."""
        return max(0, self.width_nm - self.maximum_width_loss_nm)

    @property
    def finished_maximum_width_nm(self) -> int:
        return self.width_nm + self.maximum_width_gain_nm

    @model_validator(mode="after")
    def exact_threshold_result(self) -> PcbTrackWidthMeasurement:
        if (self.arc_mid_nm is None) != (self.arc_length_nm is None):
            raise ValueError("Track-width arc midpoint and length must be supplied together")
        if self.geometry_kind != "arc" and self.arc_mid_nm is not None:
            raise ValueError("Only arc track-width measurements may carry arc geometry")
        if self.below_minimum != (self.finished_minimum_width_nm < self.minimum_width_um * 1000):
            raise ValueError("PCB track-width result does not match the exact nanometer boundary")
        if self.above_maximum != (
            self.maximum_width_um is not None
            and self.finished_maximum_width_nm > self.maximum_width_um * 1000
        ):
            raise ValueError("PCB track-width maximum result does not match the exact boundary")
        return self


class PcbTrackWidthCoverageEntry(StrictModel):
    id: Identifier
    current_screen: PcbTrackCurrentScreen | None = None
    cross_section_screen: PcbTrackCrossSectionScreen | None = None
    authored_minimum_width_um: PositiveCount | None = None
    status: Literal["COMPLETE", "INCOMPLETE"]
    basis: NonEmptyText
    net: NetName
    minimum_width_um: PositiveCount
    tracks: tuple[PcbTrackWidthMeasurement, ...]
    issues: tuple[NonEmptyText, ...] = ()
    maximum_width_loss_nm: NonNegativeCount | None = None
    width_loss_basis: NonEmptyText | None = None
    copper_layers: tuple[NonEmptyText, ...] | None = None
    maximum_width_um: PositiveCount | None = None
    maximum_width_gain_nm: NonNegativeCount | None = None
    width_gain_basis: NonEmptyText | None = None
    geometry_kind: Literal["segment", "arc"] | None = None

    @model_validator(mode="after")
    def coverage_has_measurements_or_issue(self) -> PcbTrackWidthCoverageEntry:
        has_screen = self.current_screen is not None or self.cross_section_screen is not None
        if self.current_screen is not None and self.cross_section_screen is not None:
            raise ValueError("Choose one current-width model per requirement")
        if has_screen != (self.authored_minimum_width_um is not None):
            raise ValueError("Current-screen coverage requires the authored width floor")
        if self.authored_minimum_width_um is not None and self.minimum_width_um != max(
            self.authored_minimum_width_um,
            self.current_screen.required_width_um if self.current_screen else 0,
            self.cross_section_screen.required_finished_width_um
            if self.cross_section_screen
            else 0,
        ):
            raise ValueError("Current-screen coverage must retain the effective width floor")
        if self.status == "COMPLETE" and not self.tracks:
            raise ValueError("Complete PCB track-width coverage needs measured segments")
        if self.status == "INCOMPLETE" and not self.issues:
            raise ValueError("Incomplete PCB track-width coverage must explain its gap")
        if any(item.minimum_width_um != self.minimum_width_um for item in self.tracks):
            raise ValueError("PCB track measurements must use their entry's exact threshold")
        if (self.maximum_width_loss_nm is None) != (self.width_loss_basis is None):
            raise ValueError("Track width loss requires both a bound and a reviewed basis")
        if any(
            item.maximum_width_loss_nm != (self.maximum_width_loss_nm or 0) for item in self.tracks
        ):
            raise ValueError("PCB track measurements must use their entry's width loss")
        if (self.maximum_width_gain_nm is None) != (self.width_gain_basis is None):
            raise ValueError("Track width gain requires both a bound and a reviewed basis")
        if self.maximum_width_gain_nm is not None and self.maximum_width_um is None:
            raise ValueError("Track width gain requires a maximum width")
        if self.maximum_width_um is not None and self.maximum_width_um < self.minimum_width_um:
            raise ValueError("Maximum track width must be at least the minimum width")
        if any(
            item.maximum_width_um != self.maximum_width_um
            or item.maximum_width_gain_nm != (self.maximum_width_gain_nm or 0)
            for item in self.tracks
        ):
            raise ValueError("PCB track measurements must use their entry's maximum width")
        if self.geometry_kind is not None and any(
            item.geometry_kind != self.geometry_kind for item in self.tracks
        ):
            raise ValueError("PCB track measurements must match the requested geometry")
        if self.net != "*" and any(
            item.net is None or item.net.casefold() != self.net.casefold() for item in self.tracks
        ):
            raise ValueError("PCB track measurements must match the requested net")
        if self.copper_layers is not None:
            if not self.copper_layers or len(set(self.copper_layers)) != len(self.copper_layers):
                raise ValueError("PCB track-width coverage requires distinct copper layers")
            if not all(is_canonical_copper_layer(layer) for layer in self.copper_layers):
                raise ValueError("PCB track-width coverage requires canonical copper layers")
            if any(item.layer not in self.copper_layers for item in self.tracks):
                raise ValueError("PCB track measurements must belong to the requested layers")
            if self.status == "COMPLETE" and set(self.copper_layers) != {
                item.layer for item in self.tracks
            }:
                raise ValueError(
                    "Complete PCB track-width coverage must include every requested layer"
                )
        if len({item.track_uuid.casefold() for item in self.tracks}) != len(self.tracks):
            raise ValueError("PCB track-width entry repeats a native track identity")
        return self


class PcbTrackWidthCoverageReport(StrictModel):
    """Native, source-bound measurements for explicit PCB track-width screens."""

    status: Literal["NOT_REQUESTED", "DISABLED", "COMPLETE", "INCOMPLETE", "BLOCKED"] = (
        "NOT_REQUESTED"
    )
    mode: Literal["review", "block", "off"] | None = None
    map_sha256: Digest | None = None
    board_path: RepositoryPath | None = None
    board_sha256: Digest | None = None
    snapshot_path: RepositoryPath | None = None
    snapshot_sha256: Digest | None = None
    probe_sha256: Digest | None = None
    kicad_version: NonEmptyText | None = None
    image: NonEmptyText | None = None
    netlist_sha256: Digest | None = None
    entries: tuple[PcbTrackWidthCoverageEntry, ...] = ()
    issue: NonEmptyText | None = None

    @model_validator(mode="after")
    def source_bound_when_scanned(self) -> PcbTrackWidthCoverageReport:
        if self.status in {"COMPLETE", "INCOMPLETE"}:
            if not self.entries:
                raise ValueError("Scanned PCB track-width coverage requires entries")
            if len({entry.id.casefold() for entry in self.entries}) != len(self.entries):
                raise ValueError("PCB track-width coverage repeats a requirement ID")
            complete = all(entry.status == "COMPLETE" for entry in self.entries)
            if (self.status == "COMPLETE") != complete:
                raise ValueError("PCB track-width coverage status must match its entries")
        if self.status in {"COMPLETE", "INCOMPLETE"} and any(
            item is None
            for item in (
                self.map_sha256,
                self.board_path,
                self.board_sha256,
                self.snapshot_path,
                self.snapshot_sha256,
                self.probe_sha256,
                self.kicad_version,
                self.image,
                self.netlist_sha256,
            )
        ):
            raise ValueError(
                "Scanned PCB track-width evidence must bind all source and tool inputs"
            )
        if self.status == "BLOCKED" and self.issue is None:
            raise ValueError("Blocked PCB track-width coverage must explain the evidence gap")
        return self
