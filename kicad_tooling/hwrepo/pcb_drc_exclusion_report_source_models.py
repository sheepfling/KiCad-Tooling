"""Retained, typed source facts for per-violation PCB DRC exclusions."""

from __future__ import annotations

from typing import Literal

from pydantic import model_validator

from .model_primitives import Digest, NonEmptyText, RepositoryPath, StrictModel
from .pcb_drc_project_settings import (
    PcbDrcExclusion,
    is_supported_pcb_drc_exclusion_version,
)
from .project_models import ProjectKind

PcbDrcExclusionReportSourceScanState = Literal[
    "OUT_OF_SCOPE_PROJECT_KIND",
    "UNSUPPORTED_KICAD_VERSION",
    "ABSENT",
    "SOURCE_BOUND",
    "MISSING_FROM_SOURCE_INVENTORY",
    "SOURCE_CHANGED",
    "INVALID_PATH",
    "MALFORMED",
]
PcbDrcExclusionReportSourceFailureCode = Literal[
    "missing_from_source_inventory",
    "source_changed",
    "not_regular_file",
    "invalid_repository_path",
    "read_failed",
    "decode_failed",
    "malformed_settings",
]


class PcbDrcExclusionReportSourceScan(StrictModel):
    """One parsed project-settings source plus explicit non-scan outcomes."""

    state: PcbDrcExclusionReportSourceScanState
    project_path: RepositoryPath
    project_kind: ProjectKind
    kicad_version: NonEmptyText
    source_sha256: Digest | None = None
    observed_sha256: Digest | None = None
    failure_code: PcbDrcExclusionReportSourceFailureCode | None = None
    detail: NonEmptyText | None = None
    exclusion_list_present: bool = False
    exclusions: tuple[PcbDrcExclusion, ...] = ()

    @model_validator(mode="after")
    def state_has_consistent_source_and_exclusions(
        self,
    ) -> PcbDrcExclusionReportSourceScan:
        """Keep unsupported, empty, bound, and failed captures distinguishable."""
        markers = tuple(item.marker for item in self.exclusions)
        ordered = tuple(sorted(self.exclusions, key=lambda item: (item.marker, item.comment)))
        if self.exclusions != ordered or len(markers) != len(set(markers)):
            raise ValueError("Retained PCB DRC exclusions must be ordered with unique markers")
        if self.exclusions and not self.exclusion_list_present:
            raise ValueError("Retained DRC exclusions require an authored exclusion list")

        if self.state == "SOURCE_BOUND":
            _validate_bound_scan(self)
        elif self.state == "ABSENT":
            _validate_absent_scan(self)
        elif self.state == "OUT_OF_SCOPE_PROJECT_KIND":
            _validate_out_of_scope_scan(self)
        elif self.state == "UNSUPPORTED_KICAD_VERSION":
            _validate_unsupported_scan(self)
        else:
            _validate_failure_scan(self)
        return self


def _validate_bound_scan(scan: PcbDrcExclusionReportSourceScan) -> None:
    _validate_supported_project(scan)
    if scan.source_sha256 is None or scan.observed_sha256 != scan.source_sha256:
        raise ValueError("Bound PCB DRC exclusions must match the captured project digest")
    if scan.failure_code is not None or scan.detail is not None:
        raise ValueError("Bound PCB DRC exclusions cannot contain capture failure details")


def _validate_absent_scan(scan: PcbDrcExclusionReportSourceScan) -> None:
    _validate_supported_project(scan)
    _validate_no_parsed_data(scan)
    if scan.source_sha256 is not None or scan.observed_sha256 is not None:
        raise ValueError("Absent PCB DRC settings cannot have a source digest")
    _validate_no_failure(scan)


def _validate_out_of_scope_scan(scan: PcbDrcExclusionReportSourceScan) -> None:
    if scan.project_kind in {ProjectKind.PCB, ProjectKind.PCB_ONLY}:
        raise ValueError("Out-of-scope PCB DRC exclusion state requires a non-PCB project")
    _validate_no_parsed_data(scan)
    _validate_no_digests(scan)
    _validate_no_failure(scan)


def _validate_unsupported_scan(scan: PcbDrcExclusionReportSourceScan) -> None:
    if scan.project_kind not in {ProjectKind.PCB, ProjectKind.PCB_ONLY}:
        raise ValueError("Unsupported PCB DRC exclusion version requires a PCB project")
    if is_supported_pcb_drc_exclusion_version(scan.kicad_version):
        raise ValueError("Unsupported PCB DRC exclusion state requires an unsupported version")
    _validate_no_parsed_data(scan)
    _validate_no_digests(scan)
    _validate_no_failure(scan)


def _validate_failure_scan(scan: PcbDrcExclusionReportSourceScan) -> None:
    _validate_supported_project(scan)
    _validate_no_parsed_data(scan)
    if scan.failure_code is None or scan.detail is None:
        raise ValueError("Failed PCB DRC exclusion capture must identify its failure")
    if scan.state == "MISSING_FROM_SOURCE_INVENTORY":
        if (
            scan.failure_code != "missing_from_source_inventory"
            or scan.source_sha256 is not None
            or scan.observed_sha256 is None
        ):
            raise ValueError("Missing DRC exclusion inventory must retain only observed digest")
    elif scan.state == "SOURCE_CHANGED":
        if scan.failure_code != "source_changed" or scan.source_sha256 is None:
            raise ValueError("Changed DRC exclusion source requires its expected digest")
    elif scan.state == "INVALID_PATH":
        if scan.failure_code not in {"not_regular_file", "invalid_repository_path"}:
            raise ValueError("Invalid DRC exclusion path requires a path failure code")
    elif scan.state == "MALFORMED" and scan.failure_code not in {
        "read_failed",
        "decode_failed",
        "malformed_settings",
    }:
        raise ValueError("Malformed DRC exclusion settings require a parse failure code")


def _validate_supported_project(scan: PcbDrcExclusionReportSourceScan) -> None:
    if scan.project_kind not in {ProjectKind.PCB, ProjectKind.PCB_ONLY}:
        raise ValueError("PCB DRC exclusions require a PCB project")
    if not is_supported_pcb_drc_exclusion_version(scan.kicad_version):
        raise ValueError("PCB DRC exclusions require a supported KiCad 10.0 version")


def _validate_no_parsed_data(scan: PcbDrcExclusionReportSourceScan) -> None:
    if scan.exclusion_list_present or scan.exclusions:
        raise ValueError("Non-bound PCB DRC exclusion scans cannot retain parsed rows")


def _validate_no_digests(scan: PcbDrcExclusionReportSourceScan) -> None:
    if scan.source_sha256 is not None or scan.observed_sha256 is not None:
        raise ValueError("Non-source PCB DRC exclusion outcome cannot contain digests")


def _validate_no_failure(scan: PcbDrcExclusionReportSourceScan) -> None:
    if scan.failure_code is not None or scan.detail is not None:
        raise ValueError("Non-failure PCB DRC exclusion outcome cannot contain failure details")
