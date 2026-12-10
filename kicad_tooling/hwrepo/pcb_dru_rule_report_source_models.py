"""Retained, typed source facts for custom PCB DRC rule review."""

from __future__ import annotations

from pathlib import Path
from typing import Literal

from pydantic import model_validator

from .design_lint_pcb_dru_rule_candidate_evidence import (
    SourceBoundPcbDruInput,
    is_supported_pcb_dru_kicad_version,
)
from .model_primitives import Digest, NonEmptyText, RepositoryPath, StrictModel
from .pcb_drc_rule_parser import NativeDrcRuleDeclaration
from .project_models import ProjectKind

PcbDruRuleReportSourceScanState = Literal[
    "OUT_OF_SCOPE_PROJECT_KIND",
    "UNSUPPORTED_KICAD_VERSION",
    "ABSENT",
    "SOURCE_BOUND",
    "MISSING_FROM_SOURCE_INVENTORY",
    "SOURCE_CHANGED",
    "INVALID_PATH",
    "MALFORMED",
]
PcbDruRuleReportSourceFailureCode = Literal[
    "missing_from_source_inventory",
    "source_changed",
    "not_regular_file",
    "invalid_repository_path",
    "read_failed",
    "decode_failed",
    "malformed_rules",
]


class PcbDruRuleReportSourceScan(StrictModel):
    """One exact custom-rule source scan plus explicit capture outcomes."""

    state: PcbDruRuleReportSourceScanState
    project_path: RepositoryPath
    project_kind: ProjectKind
    kicad_version: NonEmptyText
    rule_source_path: RepositoryPath
    rule_source_sha256: Digest | None = None
    rule_source_observed_sha256: Digest | None = None
    failure_source_path: RepositoryPath | None = None
    failure_source_sha256: Digest | None = None
    failure_source_observed_sha256: Digest | None = None
    failure_code: PcbDruRuleReportSourceFailureCode | None = None
    detail: NonEmptyText | None = None
    rule_declarations: tuple[NativeDrcRuleDeclaration, ...] = ()
    text_variable_marker_present: bool = False
    variable_names: tuple[str, ...] = ()
    project_source: SourceBoundPcbDruInput | None = None
    board_source: SourceBoundPcbDruInput | None = None

    @model_validator(mode="after")
    def state_has_consistent_source_facts(self) -> PcbDruRuleReportSourceScan:
        """Keep absent, authored-empty, unsupported, and failed captures distinct."""
        _validate_project_routes(self)
        _validate_declarations(self)
        _validate_paired_sources(self)
        if self.state == "SOURCE_BOUND":
            _validate_bound_scan(self)
        elif self.state == "UNSUPPORTED_KICAD_VERSION":
            _validate_unsupported_scan(self)
        elif self.state == "ABSENT":
            _validate_absent_scan(self)
        elif self.state == "OUT_OF_SCOPE_PROJECT_KIND":
            _validate_out_of_scope_scan(self)
        else:
            _validate_failure_scan(self)
        return self


def _validate_declarations(scan: PcbDruRuleReportSourceScan) -> None:
    ordinals = tuple(item.ordinal for item in scan.rule_declarations)
    if ordinals != tuple(range(1, len(ordinals) + 1)):
        raise ValueError("Retained custom DRC declarations must use contiguous source ordinals")
    if scan.variable_names != tuple(sorted(set(scan.variable_names))):
        raise ValueError("Retained custom DRC variable names must be sorted and unique")
    if scan.variable_names and not scan.text_variable_marker_present:
        raise ValueError("Retained custom DRC variable names require a source marker")


def _validate_project_routes(scan: PcbDruRuleReportSourceScan) -> None:
    expected_rule_path = Path(scan.project_path).with_suffix(".kicad_dru").as_posix()
    if scan.rule_source_path != expected_rule_path:
        raise ValueError("Custom DRC rule source path must be derived from the project source")


def _validate_paired_sources(scan: PcbDruRuleReportSourceScan) -> None:
    project_source = scan.project_source
    board_source = scan.board_source
    if (project_source is None) != (board_source is None):
        raise ValueError("Custom DRC text-variable review requires both paired source identities")
    if project_source is not None and board_source is not None:
        if project_source.role != "project" or board_source.role != "board":
            raise ValueError("Custom DRC paired source identities have inconsistent roles")
        expected_board_path = Path(scan.project_path).with_suffix(".kicad_pcb").as_posix()
        if project_source.source_path != scan.project_path or (
            board_source.source_path != expected_board_path
        ):
            raise ValueError("Custom DRC paired sources do not match the selected project")
        if not scan.text_variable_marker_present:
            raise ValueError("Custom DRC paired sources require a source text-variable marker")
        if not is_supported_pcb_dru_kicad_version(scan.kicad_version):
            raise ValueError("Custom DRC paired sources require a supported KiCad version")


def _validate_bound_scan(scan: PcbDruRuleReportSourceScan) -> None:
    if scan.project_kind not in {ProjectKind.PCB, ProjectKind.PCB_ONLY}:
        raise ValueError("Source-bound custom DRC rules require a PCB project")
    if not is_supported_pcb_dru_kicad_version(scan.kicad_version):
        raise ValueError("Source-bound custom DRC rules require a supported KiCad version")
    _validate_bound_rule_source(scan)
    if scan.failure_code is not None or scan.detail is not None:
        raise ValueError("Source-bound custom DRC rules cannot contain capture failure details")
    if scan.text_variable_marker_present and scan.project_source is None:
        raise ValueError("Supported custom DRC variables require paired project and board sources")
    _validate_no_failed_source(scan)


def _validate_unsupported_scan(scan: PcbDruRuleReportSourceScan) -> None:
    if scan.project_kind not in {ProjectKind.PCB, ProjectKind.PCB_ONLY}:
        raise ValueError("Unsupported custom DRC version requires a PCB project")
    if is_supported_pcb_dru_kicad_version(scan.kicad_version):
        raise ValueError("Unsupported custom DRC scan requires an unsupported KiCad version")
    _validate_bound_rule_source(scan)
    if scan.variable_names and scan.project_source is not None:
        raise ValueError("Unsupported custom DRC versions cannot claim paired variable review")
    if scan.failure_code is not None or scan.detail is not None:
        raise ValueError("Unsupported custom DRC scan cannot contain capture failure details")
    _validate_no_failed_source(scan)


def _validate_bound_rule_source(scan: PcbDruRuleReportSourceScan) -> None:
    if scan.rule_source_sha256 is None or (
        scan.rule_source_observed_sha256 != scan.rule_source_sha256
    ):
        raise ValueError("Bound custom DRC source must match its captured digest")


def _validate_absent_scan(scan: PcbDruRuleReportSourceScan) -> None:
    if scan.project_kind not in {ProjectKind.PCB, ProjectKind.PCB_ONLY}:
        raise ValueError("Absent custom DRC source requires a PCB project")
    if scan.rule_source_sha256 is not None or scan.rule_source_observed_sha256 is not None:
        raise ValueError("Absent custom DRC source cannot have a source digest")
    if (
        scan.rule_declarations
        or scan.text_variable_marker_present
        or scan.variable_names
        or scan.project_source
        or scan.board_source
    ):
        raise ValueError("Absent custom DRC source cannot retain parsed source facts")
    _validate_no_failure_detail(scan)
    _validate_no_failed_source(scan)


def _validate_out_of_scope_scan(scan: PcbDruRuleReportSourceScan) -> None:
    if scan.project_kind in {ProjectKind.PCB, ProjectKind.PCB_ONLY}:
        raise ValueError("Out-of-scope custom DRC scan requires a non-PCB project")
    if scan.rule_source_sha256 is not None or scan.rule_source_observed_sha256 is not None:
        raise ValueError("Out-of-scope custom DRC scan cannot have source digests")
    if (
        scan.rule_declarations
        or scan.text_variable_marker_present
        or scan.variable_names
        or scan.project_source
        or scan.board_source
    ):
        raise ValueError("Out-of-scope custom DRC scan cannot retain parsed source facts")
    _validate_no_failure_detail(scan)
    _validate_no_failed_source(scan)


def _validate_failure_scan(scan: PcbDruRuleReportSourceScan) -> None:
    if scan.project_kind not in {ProjectKind.PCB, ProjectKind.PCB_ONLY}:
        raise ValueError("Failed custom DRC capture requires a PCB project")
    if scan.failure_code is None or scan.detail is None:
        raise ValueError("Failed custom DRC capture must identify its failure")
    if scan.project_source is not None or scan.board_source is not None:
        raise ValueError("Failed custom DRC capture cannot retain an incomplete source pair")
    if scan.failure_source_path is None:
        _validate_primary_source_failure(scan)
    else:
        _validate_paired_source_failure(scan)


def _validate_primary_source_failure(scan: PcbDruRuleReportSourceScan) -> None:
    if scan.failure_source_sha256 is not None or scan.failure_source_observed_sha256 is not None:
        raise ValueError("Primary source failure cannot contain a paired-source digest")
    if scan.state == "MISSING_FROM_SOURCE_INVENTORY":
        if scan.failure_code != "missing_from_source_inventory" or (
            scan.rule_source_sha256 is not None or scan.rule_source_observed_sha256 is None
        ):
            raise ValueError("Missing custom DRC inventory state requires an observed-only digest")
    elif scan.state == "SOURCE_CHANGED":
        if scan.failure_code != "source_changed" or scan.rule_source_sha256 is None:
            raise ValueError("Changed custom DRC source requires its expected digest")
    elif scan.state == "INVALID_PATH" and scan.failure_code not in {
        "not_regular_file",
        "invalid_repository_path",
    }:
        raise ValueError("Invalid custom DRC path must identify its path failure")
    elif scan.state == "MALFORMED" and scan.failure_code not in {
        "read_failed",
        "decode_failed",
        "malformed_rules",
    }:
        raise ValueError("Malformed custom DRC source must identify its parse failure")


def _validate_paired_source_failure(scan: PcbDruRuleReportSourceScan) -> None:
    failure_source_path = scan.failure_source_path
    if failure_source_path is None:
        raise ValueError("Paired-source failure requires a failed source path")
    if scan.rule_source_sha256 is None or (
        scan.rule_source_observed_sha256 != scan.rule_source_sha256
    ):
        raise ValueError("Paired-source failure requires a bound custom DRC source")
    if not is_supported_pcb_dru_kicad_version(scan.kicad_version) or not (
        scan.text_variable_marker_present
    ):
        raise ValueError("Paired-source failure requires supported text-variable review")
    if not failure_source_path.endswith((".kicad_pro", ".kicad_pcb")):
        raise ValueError("Failed paired source must be a KiCad project or board file")
    expected_paired_paths = {
        scan.project_path,
        Path(scan.project_path).with_suffix(".kicad_pcb").as_posix(),
    }
    if failure_source_path not in expected_paired_paths:
        raise ValueError("Failed paired source does not match the selected project")
    if scan.state == "MISSING_FROM_SOURCE_INVENTORY":
        if scan.failure_code != "missing_from_source_inventory" or (
            scan.failure_source_sha256 is not None
        ):
            raise ValueError("Missing paired-source inventory requires an absent expected digest")
    elif scan.state == "SOURCE_CHANGED":
        if scan.failure_code != "source_changed" or scan.failure_source_sha256 is None:
            raise ValueError("Changed paired source requires its expected digest")
    elif scan.state == "INVALID_PATH" and scan.failure_code not in {
        "not_regular_file",
        "invalid_repository_path",
    }:
        raise ValueError("Invalid paired-source path must identify its path failure")
    elif scan.state == "MALFORMED" and scan.failure_code != "read_failed":
        raise ValueError("Unreadable paired source must use the read failure code")


def _validate_no_failure_detail(scan: PcbDruRuleReportSourceScan) -> None:
    if scan.failure_code is not None or scan.detail is not None:
        raise ValueError("Non-failure custom DRC state cannot contain failure details")


def _validate_no_failed_source(scan: PcbDruRuleReportSourceScan) -> None:
    if scan.failure_source_path is not None:
        raise ValueError("Successful custom DRC state cannot identify a failed source")
    if scan.failure_source_sha256 is not None or scan.failure_source_observed_sha256 is not None:
        raise ValueError("Successful custom DRC state cannot contain failed-source digests")
