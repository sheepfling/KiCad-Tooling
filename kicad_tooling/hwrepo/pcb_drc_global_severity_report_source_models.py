"""Retained source identity and category records for global PCB DRC settings."""

from __future__ import annotations

from typing import Literal

from pydantic import model_validator

from .design_lint_pcb_drc_global_severity_candidate_evidence import (
    WARNING_DEFAULT_DRC_SUPPORTED_VERSIONS,
)
from .model_primitives import Digest, NonEmptyText, RepositoryPath, StrictModel
from .pcb_drc_project_settings import PcbDrcCheckSeverity
from .project_models import ProjectKind

PcbDrcGlobalSeverityScanState = Literal[
    "OUT_OF_SCOPE_PROJECT_KIND",
    "UNSUPPORTED_KICAD_VERSION",
    "ABSENT",
    "SOURCE_BOUND",
    "MISSING_FROM_SOURCE_INVENTORY",
    "SOURCE_CHANGED",
    "INVALID_PATH",
    "MALFORMED",
]
PcbDrcGlobalSeverityFailureCode = Literal[
    "missing_from_source_inventory",
    "source_changed",
    "not_regular_file",
    "invalid_repository_path",
    "read_failed",
    "decode_failed",
    "malformed_settings",
]


class PcbDrcGlobalSeverityReportSourceScan(StrictModel):
    """One parsed `.kicad_pro` settings source plus explicit non-scan outcomes."""

    state: PcbDrcGlobalSeverityScanState
    project_path: RepositoryPath
    project_kind: ProjectKind
    kicad_version: NonEmptyText
    source_sha256: Digest | None = None
    observed_sha256: Digest | None = None
    failure_code: PcbDrcGlobalSeverityFailureCode | None = None
    detail: NonEmptyText | None = None
    core_severities: tuple[PcbDrcCheckSeverity, ...] | None = None
    dfm_severities: tuple[PcbDrcCheckSeverity, ...] | None = None
    warning_default_severities: tuple[PcbDrcCheckSeverity, ...] | None = None
    signal_integrity_severities: tuple[PcbDrcCheckSeverity, ...] | None = None
    electrical_severities: tuple[PcbDrcCheckSeverity, ...] | None = None
    miscellaneous_severities: tuple[PcbDrcCheckSeverity, ...] | None = None

    @model_validator(mode="after")
    def state_has_consistent_source_and_settings(self) -> PcbDrcGlobalSeverityReportSourceScan:
        """Keep absence, authored-empty, unsupported, and failed capture distinct."""
        _validate_category_order(self)
        if self.state == "SOURCE_BOUND":
            _validate_bound_scan(self)
            return self
        _validate_unbound_categories(self)
        if self.state == "ABSENT":
            _validate_absent_scan(self)
            return self
        _validate_non_source_outcome(self)
        return self


def _category_records(
    scan: PcbDrcGlobalSeverityReportSourceScan,
) -> tuple[tuple[PcbDrcCheckSeverity, ...] | None, ...]:
    return (
        scan.core_severities,
        scan.dfm_severities,
        scan.warning_default_severities,
        scan.signal_integrity_severities,
        scan.electrical_severities,
        scan.miscellaneous_severities,
    )


def _validate_category_order(scan: PcbDrcGlobalSeverityReportSourceScan) -> None:
    for records in _category_records(scan):
        if records is None:
            continue
        ids = tuple(item.check_id for item in records)
        if ids != tuple(sorted(set(ids))):
            raise ValueError("Retained PCB DRC severity records must have sorted unique IDs")


def _validate_bound_scan(scan: PcbDrcGlobalSeverityReportSourceScan) -> None:
    if scan.project_kind not in {ProjectKind.PCB, ProjectKind.PCB_ONLY}:
        raise ValueError("Bound global DRC settings require a PCB project")
    if not scan.kicad_version.startswith("10."):
        raise ValueError("Bound global DRC settings require a supported KiCad 10 version")
    if scan.source_sha256 is None or scan.observed_sha256 != scan.source_sha256:
        raise ValueError("Bound global DRC settings must match the captured source digest")
    if scan.core_severities is None:
        raise ValueError("Bound global DRC settings must retain core severity records")
    _validate_supported_categories(scan)
    if scan.failure_code is not None or scan.detail is not None:
        raise ValueError("Bound global DRC settings cannot contain capture failure details")


def _validate_supported_categories(scan: PcbDrcGlobalSeverityReportSourceScan) -> None:
    specialized = (
        scan.dfm_severities,
        scan.signal_integrity_severities,
        scan.electrical_severities,
        scan.miscellaneous_severities,
    )
    if scan.kicad_version.startswith("10.0.") and any(records is None for records in specialized):
        raise ValueError("KiCad 10.0 settings must retain each supported specialized category")
    if not scan.kicad_version.startswith("10.0.") and any(
        records is not None for records in specialized
    ):
        raise ValueError("Specialized global DRC categories require KiCad 10.0")
    if scan.kicad_version in WARNING_DEFAULT_DRC_SUPPORTED_VERSIONS:
        if scan.warning_default_severities is None:
            raise ValueError(
                "Supported warning-default settings must retain their category records"
            )
    elif scan.warning_default_severities is not None:
        raise ValueError("Warning-default global DRC category is unsupported for this version")


def _validate_unbound_categories(scan: PcbDrcGlobalSeverityReportSourceScan) -> None:
    if any(records is not None for records in _category_records(scan)):
        raise ValueError("Unbound global DRC settings cannot retain parsed category records")


def _validate_absent_scan(scan: PcbDrcGlobalSeverityReportSourceScan) -> None:
    if scan.project_kind not in {ProjectKind.PCB, ProjectKind.PCB_ONLY}:
        raise ValueError("Absent settings state requires a PCB project")
    if not scan.kicad_version.startswith("10."):
        raise ValueError("Absent settings state requires supported KiCad 10")
    if scan.source_sha256 is not None or scan.observed_sha256 is not None:
        raise ValueError("Absent global DRC settings cannot have a source digest")
    if scan.failure_code is not None or scan.detail is not None:
        raise ValueError("Absent global DRC settings cannot contain a capture failure")


def _validate_non_source_outcome(scan: PcbDrcGlobalSeverityReportSourceScan) -> None:
    if scan.state == "OUT_OF_SCOPE_PROJECT_KIND":
        if scan.project_kind in {ProjectKind.PCB, ProjectKind.PCB_ONLY}:
            raise ValueError("Out-of-scope project state requires a non-PCB project")
        _validate_no_failure_detail(scan)
        return
    if scan.state == "UNSUPPORTED_KICAD_VERSION":
        if scan.kicad_version.startswith("10."):
            raise ValueError("Unsupported-version state requires a non-KiCad-10 version")
        _validate_no_failure_detail(scan)
        return
    _validate_failure_scan(scan)


def _validate_no_failure_detail(scan: PcbDrcGlobalSeverityReportSourceScan) -> None:
    if scan.failure_code is not None or scan.detail is not None:
        raise ValueError("Non-scan outcome cannot contain capture failure details")


def _validate_failure_scan(scan: PcbDrcGlobalSeverityReportSourceScan) -> None:
    if scan.project_kind not in {ProjectKind.PCB, ProjectKind.PCB_ONLY}:
        raise ValueError("Failed global DRC capture requires a PCB project")
    if not scan.kicad_version.startswith("10."):
        raise ValueError("Failed global DRC capture requires supported KiCad 10")
    if scan.failure_code is None or scan.detail is None:
        raise ValueError("Failed global DRC capture must identify its failure")
    if scan.state == "MISSING_FROM_SOURCE_INVENTORY":
        if scan.failure_code != "missing_from_source_inventory" or (
            scan.source_sha256 is not None or scan.observed_sha256 is None
        ):
            raise ValueError("Missing inventory state must retain an observed-only digest")
    elif scan.state == "SOURCE_CHANGED":
        if scan.failure_code != "source_changed" or scan.source_sha256 is None:
            raise ValueError("Changed source state must use the source_changed failure code")
    elif scan.state == "INVALID_PATH" and scan.failure_code not in {
        "not_regular_file",
        "invalid_repository_path",
    }:
        raise ValueError("Invalid path state must identify its path failure")
    elif scan.state == "MALFORMED" and scan.failure_code not in {
        "read_failed",
        "decode_failed",
        "malformed_settings",
    }:
        raise ValueError("Malformed settings state must identify its parse failure")
