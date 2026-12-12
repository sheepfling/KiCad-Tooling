"""Case-insensitive standard-property matching for schematic integrity lint."""

from __future__ import annotations

from pathlib import Path

import pytest

from kicad_tooling.hwrepo.schematic_property_checks import schematic_duplicate_property_conflicts

pytestmark = [
    pytest.mark.design_lint,
    pytest.mark.schematic_lint,
    pytest.mark.evidence_lint,
]

_ROOT = Path(__file__).parents[1]
_VALUE_FIXTURES = Path("tests/fixtures/design_lint/duplicate-value-property")
_FOOTPRINT_FIXTURES = Path("tests/fixtures/design_lint/duplicate-footprint-property")


def _case_variant_duplicate(
    fixture_directory: Path,
    fixture_name: str,
    property_name: str,
    target_text: str,
) -> bytes:
    source = (_ROOT / fixture_directory / f"{fixture_name}.kicad_sch").read_bytes()
    exact = f'(property "{property_name}" "{target_text}"'.encode()
    variant = f'(property "{property_name.lower()}" "{target_text}"'.encode()
    if exact not in source:
        raise AssertionError("Expected a placed-symbol duplicate property to mutate")
    prefix, _, suffix = source.rpartition(exact)
    return prefix + variant + suffix


@pytest.mark.design_lint_rule(rule_id="schematic.duplicate_value_property_conflict")
def test_lowercase_value_property_name_keeps_conflicting_duplicate_visible() -> None:
    source = _case_variant_duplicate(
        _VALUE_FIXTURES,
        "fault",
        "Value",
        "Conflicting alternate value",
    )

    (conflict,) = schematic_duplicate_property_conflicts(source, "Value")

    assert conflict.property_name == "Value"
    assert conflict.values == ("Synthetic identity probe", "Conflicting alternate value")


@pytest.mark.design_lint_rule(rule_id="schematic.duplicate_value_property_conflict")
def test_lowercase_identical_value_duplicate_is_a_valid_control() -> None:
    source = _case_variant_duplicate(
        _VALUE_FIXTURES,
        "control",
        "Value",
        "Synthetic identity probe",
    )

    assert schematic_duplicate_property_conflicts(source, "Value") == ()


@pytest.mark.design_lint_rule(rule_id="schematic.duplicate_footprint_property_conflict")
def test_lowercase_footprint_property_name_keeps_conflicting_duplicate_visible() -> None:
    source = _case_variant_duplicate(
        _FOOTPRINT_FIXTURES,
        "fault",
        "Footprint",
        "Synthetic:Alternate_Module",
    )

    (conflict,) = schematic_duplicate_property_conflicts(source, "Footprint")

    assert conflict.property_name == "Footprint"
    assert conflict.values == ("Synthetic:Probe_Module", "Synthetic:Alternate_Module")


@pytest.mark.design_lint_rule(rule_id="schematic.duplicate_footprint_property_conflict")
def test_lowercase_identical_footprint_duplicate_is_a_valid_control() -> None:
    source = _case_variant_duplicate(
        _FOOTPRINT_FIXTURES,
        "control",
        "Footprint",
        "Synthetic:Probe_Module",
    )

    assert schematic_duplicate_property_conflicts(source, "Footprint") == ()
