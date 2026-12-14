"""Synthetic validation for the native LED rail ERC comparison."""

from __future__ import annotations

import json
from pathlib import Path

import pytest

from kicad_tooling.ci_hosted_led_rail_erc import (
    LED_ERC_CASES,
    native_erc_export_commands,
    validate_led_erc_baseline,
)

pytestmark = [
    pytest.mark.design_lint,
    pytest.mark.component_lint,
    pytest.mark.power_lint,
]

RULE_ID = "component.led_directly_across_supply_and_return"
OUTPUT_RULE_ID = "component.led_directly_driven_from_output"


def _write_report(
    path: Path, *, violations: list[dict[str, object]], version: str = "10.0.0"
) -> None:
    path.write_text(
        json.dumps(
            {
                "kicad_version": version,
                "coordinate_units": "mm",
                "source": "synthetic",
                "sheets": [{"path": "/", "uuid_path": "/", "violations": violations}],
            }
        ),
        encoding="utf-8",
    )


def _write_pair(
    output: Path,
    case: str,
    *,
    first: list[dict[str, object]],
    repeat: list[dict[str, object]] | None = None,
) -> None:
    _write_report(output / f"{case}.first.erc.json", violations=first)
    _write_report(
        output / f"{case}.repeat.erc.json", violations=first if repeat is None else repeat
    )


@pytest.mark.design_lint_rule(rule_id=RULE_ID)
@pytest.mark.design_lint_rule(rule_id=OUTPUT_RULE_ID)
def test_only_fault_and_control_cases_are_added_to_the_native_erc_lane() -> None:
    assert LED_ERC_CASES == (
        "direct-rails",
        "series-control",
        "parallel-resistor",
        "direct-output",
        "series-return-control",
        "parallel-output-resistor",
    )
    assert all(native_erc_export_commands(case, f"{case}.kicad_sch") for case in LED_ERC_CASES)
    assert native_erc_export_commands("custom-direct-output", "custom.kicad_sch") == ()


@pytest.mark.design_lint_rule(rule_id=RULE_ID)
@pytest.mark.design_lint_rule(rule_id=OUTPUT_RULE_ID)
def test_error_free_warning_baselines_are_typed_and_repeatable(tmp_path: Path) -> None:
    _write_pair(
        tmp_path,
        "direct-rails",
        first=[{"type": "lib_symbol_issues", "severity": "warning", "items": []}],
    )
    _write_pair(
        tmp_path,
        "series-control",
        first=[{"type": "isolated_pin_label", "severity": "warning", "items": []}],
    )
    _write_pair(
        tmp_path,
        "parallel-resistor",
        first=[
            {"type": "lib_symbol_issues", "severity": "warning", "items": []},
            {"type": "lib_symbol_issues", "severity": "warning", "items": []},
        ],
    )
    _write_pair(
        tmp_path,
        "direct-output",
        first=[
            {"type": "isolated_pin_label", "severity": "warning", "items": []},
            {"type": "lib_symbol_issues", "severity": "warning", "items": []},
            {"type": "lib_symbol_issues", "severity": "warning", "items": []},
        ],
    )
    _write_pair(
        tmp_path,
        "series-return-control",
        first=[
            {"type": "isolated_pin_label", "severity": "warning", "items": []},
            {"type": "lib_symbol_issues", "severity": "warning", "items": []},
            {"type": "lib_symbol_issues", "severity": "warning", "items": []},
            {"type": "lib_symbol_issues", "severity": "warning", "items": []},
        ],
    )
    _write_pair(
        tmp_path,
        "parallel-output-resistor",
        first=[
            {"type": "lib_symbol_issues", "severity": "warning", "items": []},
            {"type": "lib_symbol_issues", "severity": "warning", "items": []},
            {"type": "lib_symbol_issues", "severity": "warning", "items": []},
        ],
    )

    results = validate_led_erc_baseline(tmp_path, kicad_version="10.0.0")

    assert results["direct-rails"].error_types == ()
    assert results["direct-rails"].warning_types == ("lib_symbol_issues",)
    assert results["series-control"].warning_types == ("isolated_pin_label",)
    assert results["parallel-resistor"].warning_count == 2
    assert results["direct-output"].warning_types == (
        "isolated_pin_label",
        "lib_symbol_issues",
        "lib_symbol_issues",
    )
    assert results["series-return-control"].warning_count == 4
    assert results["parallel-output-resistor"].warning_count == 3
    assert all(
        result.normalized_sha256 == result.repeat_normalized_sha256 for result in results.values()
    )


@pytest.mark.design_lint_rule(rule_id=RULE_ID)
@pytest.mark.design_lint_rule(rule_id=OUTPUT_RULE_ID)
def test_native_erc_error_is_not_misreported_as_an_error_free_baseline(tmp_path: Path) -> None:
    error = [{"type": "synthetic_rule", "severity": "error", "items": []}]
    for case in LED_ERC_CASES:
        _write_pair(tmp_path, case, first=error)

    with pytest.raises(ValueError, match="error-severity findings"):
        validate_led_erc_baseline(tmp_path, kicad_version="10.0.0")


@pytest.mark.design_lint_rule(rule_id=RULE_ID)
@pytest.mark.design_lint_rule(rule_id=OUTPUT_RULE_ID)
def test_nonrepeatable_erc_reports_block_the_baseline(tmp_path: Path) -> None:
    warning = [{"type": "lib_symbol_issues", "severity": "warning", "items": []}]
    for case in LED_ERC_CASES:
        _write_pair(tmp_path, case, first=warning)
    _write_pair(
        tmp_path,
        "series-control",
        first=warning,
        repeat=[{"type": "isolated_pin_label", "severity": "warning", "items": []}],
    )

    with pytest.raises(ValueError, match="not repeatable"):
        validate_led_erc_baseline(tmp_path, kicad_version="10.0.0")


@pytest.mark.design_lint_rule(rule_id=RULE_ID)
@pytest.mark.design_lint_rule(rule_id=OUTPUT_RULE_ID)
def test_wrong_native_version_blocks_the_baseline(tmp_path: Path) -> None:
    warning = [{"type": "lib_symbol_issues", "severity": "warning", "items": []}]
    for case in LED_ERC_CASES:
        _write_pair(tmp_path, case, first=warning)
    _write_report(
        tmp_path / "parallel-resistor.repeat.erc.json",
        violations=warning,
        version="10.0.5",
    )

    with pytest.raises(ValueError, match="unexpected KiCad version"):
        validate_led_erc_baseline(tmp_path, kicad_version="10.0.0")
