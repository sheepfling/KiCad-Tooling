"""Run the complete synthetic lint report probe once per pytest process."""

from __future__ import annotations

from functools import lru_cache
from pathlib import Path

from tests.hashseed_probe_cases import HASHSEED_REPORT_FAMILIES
from tests.hashseed_process import run_hashseed_probe
from tests.json_types import JsonObject

_FAMILIES_ENV = "KICAD_TEAM_TOOLING_HASHSEED_FAMILIES"
_FULL_REPORT_DATA: tuple[JsonObject, dict[str, tuple[str, ...]]] | None = None


def hashseed_probe_reports(*, families: tuple[str, ...] | None = None) -> JsonObject:
    """Return all reports or just the requested themed report families."""
    global _FULL_REPORT_DATA

    if families is None:
        reports, family_keys = _hashseed_probe_report_data(None)
        _FULL_REPORT_DATA = reports, family_keys
        return reports
    if not families:
        raise ValueError("at least one hash-seed report family is required")
    selected = tuple(sorted(set(families)))
    unknown = sorted(set(selected) - set(HASHSEED_REPORT_FAMILIES))
    if unknown:
        raise ValueError(f"unknown hash-seed report families: {unknown}")
    if _FULL_REPORT_DATA is not None:
        all_reports, all_family_keys = _FULL_REPORT_DATA
        selected_keys = {key for family in selected for key in all_family_keys[family]}
        return {key: value for key, value in all_reports.items() if key in selected_keys}
    reports, _family_keys = _hashseed_probe_report_data(selected)
    return reports


@lru_cache(maxsize=32)
def _hashseed_probe_report_data(
    families: tuple[str, ...] | None,
) -> tuple[JsonObject, dict[str, tuple[str, ...]]]:
    payloads = run_hashseed_probe(
        probe_file=Path(__file__).resolve().parents[1] / "hashseed_probe.py",
        output_prefix="DESIGN_LINT_HASHSEED_REPORTS=",
        environment_updates={_FAMILIES_ENV: None if families is None else ",".join(families)},
    )
    comparison = {
        "report_families": payloads[0]["report_families"],
        "reports": payloads[0]["reports"],
    }
    report_families = {
        family: tuple(keys) for family, keys in comparison["report_families"].items()
    }
    expected_families = HASHSEED_REPORT_FAMILIES if families is None else families
    assert tuple(report_families) == expected_families
    return comparison["reports"], report_families
