"""Capture exact custom PCB DRC rule source and paired variable inputs."""

from __future__ import annotations

import re
from dataclasses import dataclass
from pathlib import Path
from typing import TypedDict

from .content_digest import digest_bytes
from .contracts import digest_regular_file, read_regular_bytes, repo_path
from .design_lint_pcb_dru_rule_candidate_evidence import (
    PcbDruInputRole,
    SourceBoundPcbDruInput,
    is_supported_pcb_dru_kicad_version,
)
from .model_primitives import Digest, RepositoryPath
from .pcb_drc_rule_parser import NativeDrcRuleDeclaration, native_rule_declarations
from .pcb_dru_rule_report_source_models import (
    PcbDruRuleReportSourceFailureCode,
    PcbDruRuleReportSourceScan,
    PcbDruRuleReportSourceScanState,
)
from .project_models import ProjectConfig, ProjectKind
from .source_state_models import SourceHashInventory

_TEXT_VARIABLE = re.compile(r"\$\{([^{}]+)\}")


@dataclass(frozen=True, slots=True)
class _PairedSourceFailure:
    state: PcbDruRuleReportSourceScanState
    code: PcbDruRuleReportSourceFailureCode
    path: RepositoryPath
    expected_sha256: Digest | None
    observed_sha256: Digest | None
    detail: str


class _CaptureIdentity(TypedDict):
    project_path: RepositoryPath
    project_kind: ProjectKind
    kicad_version: str
    rule_source_path: RepositoryPath


def capture_pcb_dru_rule_report_source_scan(
    root: Path,
    config: ProjectConfig,
    source_hashes: SourceHashInventory,
) -> PcbDruRuleReportSourceScan:
    """Parse one source-bound .kicad_dru plus version-required companion identities."""
    project_path = config.project
    rule_source_path = Path(project_path).with_suffix(".kicad_dru").as_posix()
    common: _CaptureIdentity = {
        "project_path": project_path,
        "project_kind": config.kind,
        "kicad_version": config.kicad_version,
        "rule_source_path": rule_source_path,
    }
    if config.kind not in {ProjectKind.PCB, ProjectKind.PCB_ONLY}:
        return PcbDruRuleReportSourceScan(state="OUT_OF_SCOPE_PROJECT_KIND", **common)

    root = root.resolve()
    expected_sha256 = source_hashes.get(rule_source_path)
    try:
        rules_file = repo_path(root, rule_source_path)
    except ValueError as exc:
        return _primary_failure(
            "INVALID_PATH",
            "invalid_repository_path",
            f"{rule_source_path}: custom DRC path is not repository-relative: {exc}",
            common=common,
            source_sha256=expected_sha256,
        )

    if not rules_file.exists():
        if expected_sha256 is None:
            return PcbDruRuleReportSourceScan(state="ABSENT", **common)
        return _primary_failure(
            "SOURCE_CHANGED",
            "source_changed",
            "Source-bound custom DRC rules disappeared during inspection",
            common=common,
            source_sha256=expected_sha256,
        )
    if not rules_file.is_file():
        return _primary_failure(
            "INVALID_PATH",
            "not_regular_file",
            "Custom DRC rules path is not a regular file",
            common=common,
            source_sha256=expected_sha256,
        )

    try:
        raw_source = read_regular_bytes(rules_file).content
    except ValueError as exc:
        detail = str(exc)
        if "regular file" in detail:
            state: PcbDruRuleReportSourceScanState = "INVALID_PATH"
            code: PcbDruRuleReportSourceFailureCode = "not_regular_file"
        elif expected_sha256 is None:
            state = "MALFORMED"
            code = "read_failed"
        else:
            state = "SOURCE_CHANGED"
            code = "source_changed"
        return _primary_failure(
            state,
            code,
            f"{rule_source_path}: could not capture stable custom DRC rules: {detail}",
            common=common,
            source_sha256=expected_sha256,
        )
    except OSError as exc:
        if not rules_file.exists():
            state: PcbDruRuleReportSourceScanState = (
                "SOURCE_CHANGED" if expected_sha256 is not None else "MALFORMED"
            )
            code: PcbDruRuleReportSourceFailureCode = (
                "source_changed" if expected_sha256 is not None else "read_failed"
            )
            return _primary_failure(
                state,
                code,
                "Custom DRC rules disappeared while being captured",
                common=common,
                source_sha256=expected_sha256,
            )
        return _primary_failure(
            "MALFORMED",
            "read_failed",
            f"{rule_source_path}: could not read custom DRC rules: {exc}",
            common=common,
            source_sha256=expected_sha256,
        )
    observed_sha256 = digest_bytes(raw_source)
    if expected_sha256 is None:
        return _primary_failure(
            "MISSING_FROM_SOURCE_INVENTORY",
            "missing_from_source_inventory",
            "Custom DRC rules are outside source-bound project inputs",
            common=common,
            observed_sha256=observed_sha256,
        )
    if observed_sha256 != expected_sha256:
        return _primary_failure(
            "SOURCE_CHANGED",
            "source_changed",
            "Custom DRC rules differ from source-bound project inputs",
            common=common,
            source_sha256=expected_sha256,
            observed_sha256=observed_sha256,
        )

    try:
        source = raw_source.decode("utf-8")
    except UnicodeError as exc:
        return _primary_failure(
            "MALFORMED",
            "decode_failed",
            f"{rule_source_path}: custom DRC rules are not UTF-8: {exc}",
            common=common,
            source_sha256=expected_sha256,
            observed_sha256=observed_sha256,
        )
    try:
        declarations = native_rule_declarations(source)
    except (TypeError, ValueError) as exc:
        return _primary_failure(
            "MALFORMED",
            "malformed_rules",
            f"{rule_source_path}: could not parse custom DRC rules: {exc}",
            common=common,
            source_sha256=expected_sha256,
            observed_sha256=observed_sha256,
        )

    text_variable_marker_present = "${" in source
    variable_names = tuple(sorted(set(_TEXT_VARIABLE.findall(source))))
    supported_version = is_supported_pcb_dru_kicad_version(config.kicad_version)
    project_source: SourceBoundPcbDruInput | None = None
    board_source: SourceBoundPcbDruInput | None = None
    if supported_version and text_variable_marker_present:
        project_source, failure = _capture_paired_source(
            root,
            project_path,
            "project",
            source_hashes,
        )
        if failure is not None:
            return _paired_failure(
                failure,
                common=common,
                source_sha256=expected_sha256,
                observed_sha256=observed_sha256,
                declarations=declarations,
                text_variable_marker_present=text_variable_marker_present,
                variable_names=variable_names,
            )
        board_path = Path(project_path).with_suffix(".kicad_pcb").as_posix()
        board_source, failure = _capture_paired_source(
            root,
            board_path,
            "board",
            source_hashes,
        )
        if failure is not None:
            return _paired_failure(
                failure,
                common=common,
                source_sha256=expected_sha256,
                observed_sha256=observed_sha256,
                declarations=declarations,
                text_variable_marker_present=text_variable_marker_present,
                variable_names=variable_names,
            )

    return PcbDruRuleReportSourceScan(
        state="SOURCE_BOUND" if supported_version else "UNSUPPORTED_KICAD_VERSION",
        **common,
        rule_source_sha256=expected_sha256,
        rule_source_observed_sha256=observed_sha256,
        rule_declarations=declarations,
        text_variable_marker_present=text_variable_marker_present,
        variable_names=variable_names,
        project_source=project_source,
        board_source=board_source,
    )


def _capture_paired_source(
    root: Path,
    relative: RepositoryPath,
    role: PcbDruInputRole,
    source_hashes: SourceHashInventory,
) -> tuple[SourceBoundPcbDruInput | None, _PairedSourceFailure | None]:
    expected_sha256 = source_hashes.get(relative)
    try:
        source_file = repo_path(root, relative)
    except ValueError as exc:
        return None, _paired_source_error(
            "INVALID_PATH",
            "invalid_repository_path",
            relative,
            expected_sha256,
            None,
            f"{relative}: paired KiCad source path is invalid: {exc}",
        )

    if not source_file.exists():
        if expected_sha256 is None:
            return None, _paired_source_error(
                "MISSING_FROM_SOURCE_INVENTORY",
                "missing_from_source_inventory",
                relative,
                None,
                None,
                f"{relative}: paired KiCad source is outside source-bound project inputs",
            )
        return None, _paired_source_error(
            "SOURCE_CHANGED",
            "source_changed",
            relative,
            expected_sha256,
            None,
            f"{relative}: source-bound paired KiCad input disappeared during capture",
        )
    if not source_file.is_file():
        return None, _paired_source_error(
            "INVALID_PATH",
            "not_regular_file",
            relative,
            expected_sha256,
            None,
            f"{relative}: paired KiCad input is not a regular file",
        )

    try:
        observed_sha256 = digest_regular_file(source_file).sha256
    except ValueError as exc:
        detail = str(exc)
        if "regular file" in detail:
            state: PcbDruRuleReportSourceScanState = "INVALID_PATH"
            code: PcbDruRuleReportSourceFailureCode = "not_regular_file"
        elif expected_sha256 is None:
            state = "MALFORMED"
            code = "read_failed"
        else:
            state = "SOURCE_CHANGED"
            code = "source_changed"
        return None, _paired_source_error(
            state,
            code,
            relative,
            expected_sha256,
            None,
            f"{relative}: could not capture stable paired KiCad source: {detail}",
        )
    except OSError as exc:
        if not source_file.exists():
            state: PcbDruRuleReportSourceScanState = (
                "SOURCE_CHANGED" if expected_sha256 is not None else "MALFORMED"
            )
            code: PcbDruRuleReportSourceFailureCode = (
                "source_changed" if expected_sha256 is not None else "read_failed"
            )
            return None, _paired_source_error(
                state,
                code,
                relative,
                expected_sha256,
                None,
                f"{relative}: paired KiCad source disappeared while being captured",
            )
        return None, _paired_source_error(
            "MALFORMED",
            "read_failed",
            relative,
            expected_sha256,
            None,
            f"{relative}: could not read paired KiCad source: {exc}",
        )
    if expected_sha256 is None:
        return None, _paired_source_error(
            "MISSING_FROM_SOURCE_INVENTORY",
            "missing_from_source_inventory",
            relative,
            None,
            observed_sha256,
            f"{relative}: paired KiCad source is outside source-bound project inputs",
        )
    if observed_sha256 != expected_sha256:
        return None, _paired_source_error(
            "SOURCE_CHANGED",
            "source_changed",
            relative,
            expected_sha256,
            observed_sha256,
            f"{relative}: paired KiCad source differs from source-bound project inputs",
        )
    return (
        SourceBoundPcbDruInput(
            source_path=relative,
            source_sha256=expected_sha256,
            role=role,
        ),
        None,
    )


def _paired_source_error(
    state: PcbDruRuleReportSourceScanState,
    code: PcbDruRuleReportSourceFailureCode,
    path: RepositoryPath,
    expected_sha256: Digest | None,
    observed_sha256: Digest | None,
    detail: str,
) -> _PairedSourceFailure:
    return _PairedSourceFailure(
        state=state,
        code=code,
        path=path,
        expected_sha256=expected_sha256,
        observed_sha256=observed_sha256,
        detail=detail,
    )


def _primary_failure(
    state: PcbDruRuleReportSourceScanState,
    code: PcbDruRuleReportSourceFailureCode,
    detail: str,
    *,
    common: _CaptureIdentity,
    source_sha256: Digest | None = None,
    observed_sha256: Digest | None = None,
    declarations: tuple[NativeDrcRuleDeclaration, ...] = (),
    variable_names: tuple[str, ...] = (),
) -> PcbDruRuleReportSourceScan:
    return PcbDruRuleReportSourceScan(
        state=state,
        **common,
        rule_source_sha256=source_sha256,
        rule_source_observed_sha256=observed_sha256,
        failure_code=code,
        detail=detail,
        rule_declarations=declarations,
        variable_names=variable_names,
    )


def _paired_failure(
    failure: _PairedSourceFailure,
    *,
    common: _CaptureIdentity,
    source_sha256: Digest,
    observed_sha256: Digest,
    declarations: tuple[NativeDrcRuleDeclaration, ...],
    text_variable_marker_present: bool,
    variable_names: tuple[str, ...],
) -> PcbDruRuleReportSourceScan:
    return PcbDruRuleReportSourceScan(
        state=failure.state,
        **common,
        rule_source_sha256=source_sha256,
        rule_source_observed_sha256=observed_sha256,
        failure_source_path=failure.path,
        failure_source_sha256=failure.expected_sha256,
        failure_source_observed_sha256=failure.observed_sha256,
        failure_code=failure.code,
        detail=failure.detail,
        rule_declarations=declarations,
        text_variable_marker_present=text_variable_marker_present,
        variable_names=variable_names,
    )
