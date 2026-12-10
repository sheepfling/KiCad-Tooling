"""Guard typed ownership and report routing for mapped power-path findings."""

from __future__ import annotations

import tomllib
from dataclasses import fields
from inspect import signature
from pathlib import Path
from typing import get_type_hints

import pytest

from kicad_tooling.hwrepo.design_lint_power_path_report_sources import (
    capture_power_path_candidate_report_source_scan,
    power_path_candidates_from_report_source_scan,
)
from kicad_tooling.hwrepo.design_lint_reconciliation_models import (
    DesignLintReportEvidenceChange,
)
from kicad_tooling.hwrepo.design_lint_report_evidence_validation import (
    SourceBoundEvidenceValidationInput,
)
from kicad_tooling.hwrepo.design_lint_report_models import DesignLintReport
from kicad_tooling.hwrepo.design_lint_report_power_path_validation import (
    PowerPathReportValidationInput,
    validate_power_path_report_sources,
)
from kicad_tooling.hwrepo.design_lint_report_status_validation import (
    CURRENT_DESIGN_LINT_REPORT_SCHEMA_VERSION,
)
from kicad_tooling.hwrepo.power_path_report_source_models import (
    PowerPathCandidateReportSourceScan,
)
from tests.lint_architecture_support import has_frozen_slots_dataclass

pytestmark = [
    pytest.mark.design_lint,
    pytest.mark.power_lint,
    pytest.mark.evidence_lint,
    pytest.mark.architecture,
]

REPOSITORY = Path(__file__).resolve().parents[1]
HWREPO = REPOSITORY / "kicad_tooling" / "hwrepo"
FUNCTIONAL_TEST = "tests/test_power_paths.py"
ARCHITECTURE_TEST = "tests/test_design_lint_architecture_mapped_power_path_report.py"


def test_power_path_report_source_owners_are_typed_and_bounded() -> None:
    owners = (
        "power_path_report_source_models.py",
        "design_lint_power_path_report_sources.py",
        "design_lint_report_power_path_validation.py",
        "design_lint_power_path_candidates.py",
    )
    for name in owners:
        path = HWREPO / name
        assert path.is_file(), f"Missing mapped power-path owner: {name}"
        assert len(path.read_text(encoding="utf-8").splitlines()) < 500

    assert has_frozen_slots_dataclass(PowerPathReportValidationInput)
    assert tuple(field.name for field in fields(PowerPathReportValidationInput)) == (
        "findings",
        "mapped_path_source_scan",
        "same_voltage_source_rows",
        "mapped_check_runs",
        "report_netlist_sha256",
        "schema_version",
        "findings_complete",
    )
    assert get_type_hints(validate_power_path_report_sources)["inputs"] is (
        PowerPathReportValidationInput
    )
    assert tuple(signature(validate_power_path_report_sources).parameters) == ("inputs",)
    assert tuple(signature(capture_power_path_candidate_report_source_scan).parameters) == (
        "candidates",
        "mapped_check_runs",
        "report_netlist_sha256",
    )
    assert tuple(signature(power_path_candidates_from_report_source_scan).parameters) == (
        "source_scan",
    )
    assert PowerPathCandidateReportSourceScan.model_fields["candidates"].is_required()
    assert "power_path_candidate_source_scan" in DesignLintReport.model_fields
    assert CURRENT_DESIGN_LINT_REPORT_SCHEMA_VERSION == "60"
    assert "power_path_candidate_source_scan" in get_type_hints(SourceBoundEvidenceValidationInput)


def test_live_and_saved_routes_share_one_candidate_projector() -> None:
    source = (HWREPO / "design_lint_power_path_candidates.py").read_text(encoding="utf-8")
    restore = (HWREPO / "design_lint_power_path_report_sources.py").read_text(encoding="utf-8")
    report_validation = (HWREPO / "design_lint_report_power_validation.py").read_text(
        encoding="utf-8"
    )
    assert "power_path_candidate_from_source_evidence(" in source
    assert "power_path_candidate_from_source_evidence(" in restore
    assert "validate_power_path_report_sources(" in report_validation
    power_validation = (HWREPO / "design_lint_report_power_path_validation.py").read_text(
        encoding="utf-8"
    )
    assert "_validate_mapped_power_path_source(" in power_validation
    assert "validate_same_voltage_power_input_findings(" in power_validation


def test_source_scan_is_reconciliation_evidence_and_has_test_routes() -> None:
    change = DesignLintReportEvidenceChange(
        report_field="power_path_candidate_source_scan",
        baseline_sha256="a" * 64,
        current_sha256="b" * 64,
    )
    assert change.report_field == "power_path_candidate_source_scan"

    source_map = tomllib.loads((REPOSITORY / "quality-gates.toml").read_text(encoding="utf-8"))
    relationships = {
        item["source"]: set(item["tests"])
        for item in source_map["checks"]["source_test_coverage"]["relationships"]
    }
    expected = {
        "kicad_tooling/hwrepo/power_path_report_source_models.py": {
            FUNCTIONAL_TEST,
            ARCHITECTURE_TEST,
        },
        "kicad_tooling/hwrepo/design_lint_power_path_report_sources.py": {
            FUNCTIONAL_TEST,
            ARCHITECTURE_TEST,
        },
        "kicad_tooling/hwrepo/design_lint_report_power_path_validation.py": {
            FUNCTIONAL_TEST,
            ARCHITECTURE_TEST,
        },
    }
    for owner, tests in expected.items():
        assert owner in relationships
        assert tests <= relationships[owner]
