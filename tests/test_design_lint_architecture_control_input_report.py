"""Guard control report-source ownership, size, and consumer source mapping."""

from __future__ import annotations

import tomllib
from dataclasses import fields
from inspect import signature
from pathlib import Path
from typing import get_type_hints

import pytest

from kicad_tooling.hwrepo.control_candidate_report_source_models import (
    ControlCandidateReportSourceScan,
)
from kicad_tooling.hwrepo.control_candidate_report_source_projection import (
    capture_control_candidate_report_source_scan,
    control_candidates_from_report_source_scan,
)
from kicad_tooling.hwrepo.design_lint_reconciliation_models import (
    DesignLintReportEvidenceChange,
)
from kicad_tooling.hwrepo.design_lint_report_control_candidate_validation import (
    ControlCandidateReportValidationInput,
    validate_control_candidate_report_sources,
)
from kicad_tooling.hwrepo.design_lint_report_models import DesignLintReport
from kicad_tooling.hwrepo.design_lint_report_status_validation import (
    CURRENT_DESIGN_LINT_REPORT_SCHEMA_VERSION,
)
from tests.lint_architecture_support import has_frozen_slots_dataclass

pytestmark = [
    pytest.mark.design_lint,
    pytest.mark.evidence_lint,
    pytest.mark.power_lint,
    pytest.mark.architecture,
]

REPOSITORY = Path(__file__).resolve().parents[1]
HWREPO = REPOSITORY / "kicad_tooling" / "hwrepo"
FUNCTIONAL_TEST = "tests/test_design_lint_report_control_input_source.py"
ARCHITECTURE_TEST = "tests/test_design_lint_architecture_control_input_report.py"


def test_control_report_source_owners_are_typed_and_bounded() -> None:
    owners = (
        HWREPO / "design_lint_control_candidate_evidence.py",
        HWREPO / "control_candidate_report_source_models.py",
        HWREPO / "control_candidate_report_source_projection.py",
        HWREPO / "design_lint_report_control_candidate_validation.py",
    )
    assert all(owner.is_file() for owner in owners)
    assert all(len(owner.read_text(encoding="utf-8").splitlines()) < 500 for owner in owners)
    assert has_frozen_slots_dataclass(ControlCandidateReportValidationInput)
    assert tuple(field.name for field in fields(ControlCandidateReportValidationInput)) == (
        "findings",
        "source_scan",
        "coverage",
        "report_netlist_sha256",
        "require_source_scan",
        "findings_complete",
        "schema_version",
    )
    assert get_type_hints(validate_control_candidate_report_sources)["inputs"] is (
        ControlCandidateReportValidationInput
    )
    assert tuple(signature(validate_control_candidate_report_sources).parameters) == ("inputs",)
    assert tuple(signature(capture_control_candidate_report_source_scan).parameters) == (
        "candidates",
        "coverage",
        "netlist_sha256",
    )
    assert tuple(signature(control_candidates_from_report_source_scan).parameters) == (
        "source_scan",
    )
    assert ControlCandidateReportSourceScan.model_fields["candidates"].is_required()
    assert "control_candidate_source_scan" in DesignLintReport.model_fields
    assert CURRENT_DESIGN_LINT_REPORT_SCHEMA_VERSION == "60"


def test_source_scan_is_reconciliation_evidence_and_has_test_routes() -> None:
    change = DesignLintReportEvidenceChange(
        report_field="control_candidate_source_scan",
        baseline_sha256="a" * 64,
        current_sha256="b" * 64,
    )
    assert change.report_field == "control_candidate_source_scan"

    source_map = tomllib.loads((REPOSITORY / "quality-gates.toml").read_text(encoding="utf-8"))
    relationships = {
        item["source"]: set(item["tests"])
        for item in source_map["checks"]["source_test_coverage"]["relationships"]
    }
    expected = {
        "kicad_tooling/hwrepo/design_lint_control_candidate_evidence.py": {
            "tests/test_design_lint_control_candidate_evidence.py",
            FUNCTIONAL_TEST,
        },
        "kicad_tooling/hwrepo/design_lint_control_candidates.py": {
            "tests/test_design_lint_control_candidate_evidence.py",
            FUNCTIONAL_TEST,
        },
        "kicad_tooling/hwrepo/control_candidate_report_source_models.py": {
            FUNCTIONAL_TEST,
            ARCHITECTURE_TEST,
        },
        "kicad_tooling/hwrepo/control_candidate_report_source_projection.py": {
            FUNCTIONAL_TEST,
            ARCHITECTURE_TEST,
        },
        "kicad_tooling/hwrepo/design_lint_report_control_candidate_validation.py": {
            FUNCTIONAL_TEST,
            ARCHITECTURE_TEST,
            "tests/test_design_lint_architecture_report_validation.py",
        },
    }
    for owner, tests in expected.items():
        assert owner in relationships
        assert tests <= relationships[owner]
