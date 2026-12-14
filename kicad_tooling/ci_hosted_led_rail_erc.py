"""Validate repeatable native ERC baselines for synthetic LED path fixtures."""

from __future__ import annotations

import hashlib
from dataclasses import dataclass
from pathlib import Path

from .ci_hosted_support import normalized_erc_report_bytes
from .hwrepo.contracts import read_kicad_erc_report

LED_ERC_CASES = (
    "direct-rails",
    "series-control",
    "parallel-resistor",
    "direct-output",
    "series-return-control",
    "parallel-output-resistor",
)


@dataclass(frozen=True, slots=True)
class LedErcBaseline:
    """Stable diagnostic summary for one repeatable, error-free native export."""

    normalized_sha256: str
    repeat_normalized_sha256: str
    error_types: tuple[str, ...]
    warning_types: tuple[str, ...]
    warning_count: int


def native_erc_export_commands(case: str, filename: str) -> tuple[str, ...]:
    """Return the repeatable native ERC shell command for mapped cases only."""
    if case not in LED_ERC_CASES:
        return ()
    command = (
        f"for run in first repeat; do kicad-cli sch erc --format json --severity-all "
        f'--output "/output/{case}.${{run}}.erc.json" "/fixtures/{filename}"; done\n'
    )
    return (command,)


def erc_baseline_log_fields(
    baseline: LedErcBaseline | None,
) -> dict[str, str]:
    """Build stable hosted-event fields for a captured or omitted ERC case."""
    if baseline is None:
        return {
            "erc_status": "not-captured",
            "erc_error_types": "not-captured",
            "erc_warning_types": "not-captured",
            "erc_warning_count": "not-captured",
            "erc_normalized_sha256": "not-captured",
            "repeat_erc_normalized_sha256": "not-captured",
        }
    return {
        "erc_status": "captured",
        "erc_error_types": ";".join(baseline.error_types) or "none",
        "erc_warning_types": ";".join(baseline.warning_types) or "none",
        "erc_warning_count": str(baseline.warning_count),
        "erc_normalized_sha256": baseline.normalized_sha256,
        "repeat_erc_normalized_sha256": baseline.repeat_normalized_sha256,
    }


def validate_led_erc_baseline(
    output: Path,
    *,
    kicad_version: str,
) -> dict[str, LedErcBaseline]:
    """Require repeatable, error-free ERC evidence for the selected LED cases."""
    results: dict[str, LedErcBaseline] = {}
    for case in LED_ERC_CASES:
        reports = tuple(
            read_kicad_erc_report(output / f"{case}.{run}.erc.json") for run in ("first", "repeat")
        )
        if any(report.kicad_version != kicad_version for report in reports):
            raise ValueError(f"Native LED ERC {case} report has an unexpected KiCad version")
        normalized = tuple(normalized_erc_report_bytes(report) for report in reports)
        if normalized[0] != normalized[1]:
            raise ValueError(f"Native LED ERC {case} report is not repeatable")
        error_types = tuple(
            sorted(item.type for item in reports[0].violations if item.severity == "error")
        )
        if error_types:
            raise ValueError(f"Native LED ERC {case} has error-severity findings: {error_types}")
        warning_types = tuple(
            sorted(item.type for item in reports[0].violations if item.severity == "warning")
        )
        results[case] = LedErcBaseline(
            normalized_sha256=hashlib.sha256(normalized[0]).hexdigest(),
            repeat_normalized_sha256=hashlib.sha256(normalized[1]).hexdigest(),
            error_types=error_types,
            warning_types=warning_types,
            warning_count=len(warning_types),
        )
    return results
