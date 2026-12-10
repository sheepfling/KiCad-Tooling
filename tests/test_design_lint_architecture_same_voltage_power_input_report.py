"""Guard theme ownership and source-test routing for supply-split reports."""

from __future__ import annotations

from dataclasses import fields
from inspect import signature
from pathlib import Path
from typing import get_type_hints

import pytest

from kicad_tooling.hwrepo.design_lint_reconciliation_models import (
    DesignLintReportEvidenceChange,
)
from kicad_tooling.hwrepo.design_lint_report_same_voltage_power_input_validation import (
    SameVoltagePowerInputReportValidationInput,
    validate_same_voltage_power_input_findings,
)
from kicad_tooling.hwrepo.same_voltage_power_input_report_models import (
    SameVoltagePowerInputAssignmentSource,
    SameVoltagePowerInputSplitSource,
)

pytestmark = [
    pytest.mark.design_lint,
    pytest.mark.component_lint,
    pytest.mark.power_lint,
    pytest.mark.evidence_lint,
    pytest.mark.architecture,
]

REPOSITORY = Path(__file__).resolve().parents[1]
HWREPO = REPOSITORY / "kicad_tooling" / "hwrepo"


def test_report_source_and_validator_have_focused_typed_owners() -> None:
    owners = (
        HWREPO / "same_voltage_power_input_report_models.py",
        HWREPO / "design_lint_same_voltage_power_input_report_candidates.py",
        HWREPO / "design_lint_report_same_voltage_power_input_validation.py",
    )
    assert all(len(owner.read_text(encoding="utf-8").splitlines()) < 500 for owner in owners)
    assert tuple(signature(validate_same_voltage_power_input_findings).parameters) == ("inputs",)
    assert get_type_hints(validate_same_voltage_power_input_findings)["inputs"] is (
        SameVoltagePowerInputReportValidationInput
    )
    assert tuple(field.name for field in fields(SameVoltagePowerInputReportValidationInput)) == (
        "findings",
        "source_rows",
        "report_netlist_sha256",
        "require_source_rows",
        "findings_complete",
    )
    assert (
        SameVoltagePowerInputSplitSource.model_fields["assignments"].annotation
        == tuple[SameVoltagePowerInputAssignmentSource, ...]
    )


def test_new_source_and_test_owners_are_declared_in_alphus_map() -> None:
    source_map = (REPOSITORY / "quality-gates.toml").read_text(encoding="utf-8")
    for owner in (
        "kicad_tooling/hwrepo/same_voltage_power_input_report_models.py",
        "kicad_tooling/hwrepo/design_lint_same_voltage_power_input_report_candidates.py",
        "kicad_tooling/hwrepo/design_lint_report_same_voltage_power_input_validation.py",
    ):
        assert f'source = "{owner}"' in source_map
    assert '"tests/test_design_lint_report_same_voltage_power_input_split.py"' in source_map


def test_source_rows_are_part_of_the_reconciliation_evidence_field_contract() -> None:
    change = DesignLintReportEvidenceChange(
        report_field="same_voltage_power_input_sources",
        baseline_sha256="a" * 64,
        current_sha256="b" * 64,
    )
    assert change.report_field == "same_voltage_power_input_sources"
