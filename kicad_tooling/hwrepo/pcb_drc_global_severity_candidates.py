"""Build the eight global DRC severity review families from typed settings."""

from __future__ import annotations

from .design_lint_pcb_drc_global_severity_candidate_evidence import (
    PcbDrcSeverityCandidate,
    PcbDrcSeverityCategory,
    PcbDrcSeverityFindingEvidence,
    PcbDrcSeverityRuleId,
    SourceBoundPcbDrcSettings,
)
from .pcb_drc_global_severity_report_source_models import (
    PcbDrcGlobalSeverityReportSourceScan,
)
from .pcb_drc_project_settings import PcbDrcCheckSeverity

PCB_DRC_GLOBAL_SEVERITY_RULE_IDS = frozenset(
    {
        "pcb.core_drc_check_ignored",
        "pcb.core_drc_check_warning",
        "pcb.dfm_drc_check_ignored",
        "pcb.dfm_drc_check_warning",
        "pcb.warning_default_drc_check_ignored",
        "pcb.signal_integrity_drc_check_downgraded",
        "pcb.electrical_drc_check_downgraded",
        "pcb.miscellaneous_drc_check_downgraded",
    }
)


def ignored_core_native_drc_check_candidates_from_settings(
    settings: SourceBoundPcbDrcSettings,
) -> tuple[PcbDrcSeverityCandidate, ...]:
    """Review explicitly ignored core checks recorded in a bound settings source."""
    return tuple(
        _severity_candidate(
            settings,
            check,
            category="core",
            rule_id="pcb.core_drc_check_ignored",
            message=(
                f"Core native DRC check {check.check_id!r} is configured as Ignore; "
                "confirm that suppressing this check is intentional."
            ),
        )
        for check in settings.configured_severities
        if check.configured_severity == "ignore"
    )


def ignored_dfm_native_drc_check_candidates_from_settings(
    settings: SourceBoundPcbDrcSettings,
) -> tuple[PcbDrcSeverityCandidate, ...]:
    """Review Error-default DFM checks explicitly set to Ignore."""
    return tuple(
        _severity_candidate(
            settings,
            check,
            category="dfm",
            rule_id="pcb.dfm_drc_check_ignored",
            message=(
                f"Documented Error-default DFM DRC check {check.check_id!r} is configured "
                "as Ignore; confirm that suppressing this check is intentional."
            ),
        )
        for check in settings.configured_severities
        if check.configured_severity == "ignore"
    )


def warning_core_native_drc_check_candidates_from_settings(
    settings: SourceBoundPcbDrcSettings,
) -> tuple[PcbDrcSeverityCandidate, ...]:
    """Review Error-default core checks explicitly downgraded to Warning."""
    return tuple(
        _severity_candidate(
            settings,
            check,
            category="core",
            rule_id="pcb.core_drc_check_warning",
            message=(
                f"Error-default core DRC check {check.check_id!r} is configured as Warning; "
                "confirm that lowering its severity is intentional."
            ),
        )
        for check in settings.configured_severities
        if check.configured_severity == "warning"
    )


def warning_dfm_native_drc_check_candidates_from_settings(
    settings: SourceBoundPcbDrcSettings,
) -> tuple[PcbDrcSeverityCandidate, ...]:
    """Review Error-default DFM checks explicitly downgraded to Warning."""
    return tuple(
        _severity_candidate(
            settings,
            check,
            category="dfm",
            rule_id="pcb.dfm_drc_check_warning",
            message=(
                f"Documented Error-default DFM DRC check {check.check_id!r} is configured "
                "as Warning; confirm that lowering its severity is intentional."
            ),
        )
        for check in settings.configured_severities
        if check.configured_severity == "warning"
    )


def downgraded_signal_integrity_drc_check_candidates_from_settings(
    settings: SourceBoundPcbDrcSettings,
) -> tuple[PcbDrcSeverityCandidate, ...]:
    """Review Error-default signal-integrity checks set below Error."""
    return tuple(
        _severity_candidate(
            settings,
            check,
            category="signal_integrity",
            rule_id="pcb.signal_integrity_drc_check_downgraded",
            message=_downgrade_message("signal-integrity", check),
        )
        for check in settings.configured_severities
        if check.configured_severity in {"ignore", "warning"}
    )


def downgraded_electrical_drc_check_candidates_from_settings(
    settings: SourceBoundPcbDrcSettings,
) -> tuple[PcbDrcSeverityCandidate, ...]:
    """Review Error-default electrical checks set below Error."""
    return tuple(
        _severity_candidate(
            settings,
            check,
            category="electrical",
            rule_id="pcb.electrical_drc_check_downgraded",
            message=_downgrade_message("electrical", check),
        )
        for check in settings.configured_severities
        if check.configured_severity in {"ignore", "warning"}
    )


def downgraded_miscellaneous_drc_check_candidates_from_settings(
    settings: SourceBoundPcbDrcSettings,
) -> tuple[PcbDrcSeverityCandidate, ...]:
    """Review Error-default miscellaneous checks set below Error."""
    return tuple(
        _severity_candidate(
            settings,
            check,
            category="miscellaneous",
            rule_id="pcb.miscellaneous_drc_check_downgraded",
            message=_downgrade_message("miscellaneous", check),
        )
        for check in settings.configured_severities
        if check.configured_severity in {"ignore", "warning"}
    )


def ignored_warning_default_native_drc_check_candidates_from_settings(
    settings: SourceBoundPcbDrcSettings,
) -> tuple[PcbDrcSeverityCandidate, ...]:
    """Review Warning-default native checks explicitly disabled as Ignore."""
    return tuple(
        _severity_candidate(
            settings,
            check,
            category="warning_default",
            rule_id="pcb.warning_default_drc_check_ignored",
            message=(
                f"Warning-default native DRC check {check.check_id!r} is configured as Ignore; "
                "confirm that disabling this check is intentional."
            ),
        )
        for check in settings.configured_severities
        if check.configured_severity == "ignore"
    )


def pcb_drc_global_severity_candidates_from_report_source(
    scan: PcbDrcGlobalSeverityReportSourceScan,
) -> tuple[PcbDrcSeverityCandidate, ...]:
    """Rebuild all global severity candidates from one retained source scan."""
    if scan.state in {
        "MISSING_FROM_SOURCE_INVENTORY",
        "SOURCE_CHANGED",
        "INVALID_PATH",
        "MALFORMED",
    }:
        raise ValueError(scan.detail or "Global PCB DRC settings could not be source-bound")
    if scan.state != "SOURCE_BOUND":
        return ()

    candidates: list[PcbDrcSeverityCandidate] = []
    if (settings := _settings_from_records(scan, scan.core_severities)) is not None:
        candidates.extend(ignored_core_native_drc_check_candidates_from_settings(settings))
    if (settings := _settings_from_records(scan, scan.dfm_severities)) is not None:
        candidates.extend(ignored_dfm_native_drc_check_candidates_from_settings(settings))
    if (settings := _settings_from_records(scan, scan.warning_default_severities)) is not None:
        candidates.extend(
            ignored_warning_default_native_drc_check_candidates_from_settings(settings)
        )
    if (settings := _settings_from_records(scan, scan.core_severities)) is not None:
        candidates.extend(warning_core_native_drc_check_candidates_from_settings(settings))
    if (settings := _settings_from_records(scan, scan.dfm_severities)) is not None:
        candidates.extend(warning_dfm_native_drc_check_candidates_from_settings(settings))
    if (settings := _settings_from_records(scan, scan.signal_integrity_severities)) is not None:
        candidates.extend(downgraded_signal_integrity_drc_check_candidates_from_settings(settings))
    if (settings := _settings_from_records(scan, scan.electrical_severities)) is not None:
        candidates.extend(downgraded_electrical_drc_check_candidates_from_settings(settings))
    if (settings := _settings_from_records(scan, scan.miscellaneous_severities)) is not None:
        candidates.extend(downgraded_miscellaneous_drc_check_candidates_from_settings(settings))
    return tuple(candidates)


def _settings_from_records(
    scan: PcbDrcGlobalSeverityReportSourceScan,
    records: tuple[PcbDrcCheckSeverity, ...] | None,
) -> SourceBoundPcbDrcSettings | None:
    if records is None:
        return None
    if scan.source_sha256 is None:
        raise ValueError("Bound global DRC settings are missing their source digest")
    return SourceBoundPcbDrcSettings(
        project_path=scan.project_path,
        source_sha256=scan.source_sha256,
        project_kind=scan.project_kind,
        kicad_version=scan.kicad_version,
        configured_severities=records,
    )


def _severity_candidate(
    settings: SourceBoundPcbDrcSettings,
    check: PcbDrcCheckSeverity,
    *,
    category: PcbDrcSeverityCategory,
    rule_id: PcbDrcSeverityRuleId,
    message: str,
) -> PcbDrcSeverityCandidate:
    source = PcbDrcSeverityFindingEvidence(
        settings=settings,
        configured_check=check,
        category=category,
        rule_id=rule_id,
    )
    return PcbDrcSeverityCandidate.from_source_evidence(
        source,
        subject=(f"{settings.project_path}#board/design_settings/rule_severities/{check.check_id}"),
        message=message,
    )


def _downgrade_message(category: str, check: PcbDrcCheckSeverity) -> str:
    return (
        f"Error-default {category.replace('_', '-')} DRC check {check.check_id!r} "
        f"is configured as {check.configured_severity.title()}; confirm lowering its "
        "severity is intentional."
    )
