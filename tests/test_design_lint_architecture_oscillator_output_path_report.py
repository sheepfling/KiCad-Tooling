"""Guard typed ownership for saved mapped oscillator-path reports."""

from __future__ import annotations

import tomllib
from dataclasses import fields
from inspect import signature
from pathlib import Path
from typing import get_args, get_type_hints

import pytest

from kicad_tooling.hwrepo.design_lint_oscillator_output_path_report_sources import (
    capture_oscillator_output_path_report_source_scan,
    oscillator_output_path_candidates_from_report_source_scan,
)
from kicad_tooling.hwrepo.design_lint_reconciliation_models import DesignLintReportEvidenceChange
from kicad_tooling.hwrepo.design_lint_report_evidence_validation import (
    SourceBoundEvidenceValidationInput,
)
from kicad_tooling.hwrepo.design_lint_report_models import DesignLintReport
from kicad_tooling.hwrepo.design_lint_report_oscillator_output_path_validation import (
    OscillatorOutputPathReportValidationInput,
    validate_oscillator_output_path_report_sources,
)
from kicad_tooling.hwrepo.design_lint_report_power_validation import PowerReportValidationInput
from kicad_tooling.hwrepo.design_lint_report_status_validation import (
    CURRENT_DESIGN_LINT_REPORT_SCHEMA_VERSION,
)
from kicad_tooling.hwrepo.design_lint_types import Candidate
from kicad_tooling.hwrepo.oscillator_output_path_candidate_evidence import (
    OscillatorOutputPathCandidate,
)
from kicad_tooling.hwrepo.oscillator_output_path_report_source_models import (
    OscillatorOutputPathCandidateReportSourceScan,
)
from tests.lint_architecture_support import has_frozen_slots_dataclass

pytestmark = [
    pytest.mark.design_lint,
    pytest.mark.component_lint,
    pytest.mark.evidence_lint,
    pytest.mark.architecture,
]

REPOSITORY = Path(__file__).resolve().parents[1]
HWREPO = REPOSITORY / "kicad_tooling" / "hwrepo"
FUNCTIONAL_TEST = "tests/test_design_lint_report_oscillator_output_path_source.py"
ARCHITECTURE_TEST = "tests/test_design_lint_architecture_oscillator_output_path_report.py"


def test_report_sources_and_validation_have_single_typed_owners() -> None:
    owners = (
        "oscillator_output_path_report_source_models.py",
        "design_lint_oscillator_output_path_report_sources.py",
        "design_lint_report_oscillator_output_path_validation.py",
    )
    for name in owners:
        path = HWREPO / name
        assert path.is_file(), f"Missing oscillator report owner: {name}"
        assert len(path.read_text(encoding="utf-8").splitlines()) < 500

    assert OscillatorOutputPathCandidateReportSourceScan.model_fields["path_map"].is_required()
    assert OscillatorOutputPathCandidateReportSourceScan.model_fields["candidates"].is_required()
    assert has_frozen_slots_dataclass(OscillatorOutputPathReportValidationInput)
    assert tuple(field.name for field in fields(OscillatorOutputPathReportValidationInput)) == (
        "findings",
        "source_scan",
        "mapped_check_runs",
        "report_netlist_sha256",
        "schema_version",
        "findings_complete",
    )
    assert get_type_hints(validate_oscillator_output_path_report_sources)["inputs"] is (
        OscillatorOutputPathReportValidationInput
    )
    assert tuple(signature(validate_oscillator_output_path_report_sources).parameters) == (
        "inputs",
    )
    assert tuple(signature(capture_oscillator_output_path_report_source_scan).parameters) == (
        "candidates",
        "mapped_check_runs",
        "report_netlist_sha256",
        "path_map",
    )
    candidate_iterable_type = get_type_hints(capture_oscillator_output_path_report_source_scan)[
        "candidates"
    ]
    assert set(get_args(get_args(candidate_iterable_type)[0])) == {
        Candidate,
        OscillatorOutputPathCandidate,
    }
    assert tuple(
        signature(oscillator_output_path_candidates_from_report_source_scan).parameters
    ) == ("source_scan",)
    assert "oscillator_output_path_candidate_source_scan" in DesignLintReport.model_fields
    assert "oscillator_source_scan" in get_type_hints(SourceBoundEvidenceValidationInput)
    assert "oscillator_source_scan" in get_type_hints(PowerReportValidationInput)
    assert CURRENT_DESIGN_LINT_REPORT_SCHEMA_VERSION == "60"


def test_live_and_saved_reports_share_oscillator_candidate_projection() -> None:
    live_owner = (HWREPO / "oscillator_output_path_candidate_evidence.py").read_text(
        encoding="utf-8"
    )
    restore_owner = (HWREPO / "design_lint_oscillator_output_path_report_sources.py").read_text(
        encoding="utf-8"
    )
    validation_owner = (
        HWREPO / "design_lint_report_oscillator_output_path_validation.py"
    ).read_text(encoding="utf-8")
    assert "project_oscillator_output_path_candidate(source_evidence)" in live_owner
    assert "OscillatorOutputPathCandidate.from_source_evidence(" in restore_owner
    assert "validate_report_candidate_projection(" in validation_owner

    change = DesignLintReportEvidenceChange(
        report_field="oscillator_output_path_candidate_source_scan",
        baseline_sha256="a" * 64,
        current_sha256="b" * 64,
    )
    assert change.report_field == "oscillator_output_path_candidate_source_scan"


def test_alphus_source_test_map_records_all_route_owners() -> None:
    source_map = tomllib.loads((REPOSITORY / "quality-gates.toml").read_text(encoding="utf-8"))
    relationships = {
        item["source"]: set(item["tests"])
        for item in source_map["checks"]["source_test_coverage"]["relationships"]
    }
    expected = {
        "kicad_tooling/hwrepo/oscillator_output_path_report_source_models.py",
        "kicad_tooling/hwrepo/design_lint_oscillator_output_path_report_sources.py",
        "kicad_tooling/hwrepo/design_lint_report_oscillator_output_path_validation.py",
        "kicad_tooling/hwrepo/design_lint_report_power_validation.py",
    }
    assert expected <= relationships.keys()
    for owner in expected:
        assert {FUNCTIONAL_TEST, ARCHITECTURE_TEST} <= relationships[owner]
