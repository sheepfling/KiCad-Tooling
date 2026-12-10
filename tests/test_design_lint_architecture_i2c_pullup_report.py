"""Guard the I2C pull-up report route's typed owners and source map."""

from __future__ import annotations

import tomllib
from dataclasses import fields
from inspect import signature
from pathlib import Path
from typing import get_type_hints

import pytest

from kicad_tooling.hwrepo.design_lint_i2c_pullup_report_source_projection import (
    capture_i2c_pullup_candidate_report_source_scan,
    i2c_pullup_candidates_from_report_source_scan,
)
from kicad_tooling.hwrepo.design_lint_reconciliation_models import (
    DesignLintReportEvidenceChange,
)
from kicad_tooling.hwrepo.design_lint_report_i2c_pullup_validation import (
    I2cPullupCandidateReportValidationInput,
    validate_i2c_pullup_candidate_report_sources,
)
from kicad_tooling.hwrepo.i2c_pullup_report_source_models import (
    I2cPullupCandidateReportSourceScan,
)
from tests.lint_architecture_support import has_frozen_slots_dataclass

pytestmark = [
    pytest.mark.design_lint,
    pytest.mark.interface_lint,
    pytest.mark.evidence_lint,
    pytest.mark.architecture,
]

REPOSITORY = Path(__file__).resolve().parents[1]
HWREPO = REPOSITORY / "kicad_tooling" / "hwrepo"


def test_report_source_and_replay_owners_are_typed_and_bounded() -> None:
    owners = (
        HWREPO / "i2c_pullup_report_source_models.py",
        HWREPO / "design_lint_i2c_pullup_report_source_projection.py",
        HWREPO / "design_lint_report_i2c_pullup_validation.py",
    )
    assert all(owner.is_file() for owner in owners)
    assert all(len(owner.read_text(encoding="utf-8").splitlines()) < 500 for owner in owners)
    assert has_frozen_slots_dataclass(I2cPullupCandidateReportValidationInput)
    assert tuple(field.name for field in fields(I2cPullupCandidateReportValidationInput)) == (
        "findings",
        "source_scan",
        "coverage",
        "report_netlist_sha256",
        "require_source_scan",
        "findings_complete",
    )
    assert get_type_hints(validate_i2c_pullup_candidate_report_sources)["inputs"] is (
        I2cPullupCandidateReportValidationInput
    )
    assert tuple(signature(validate_i2c_pullup_candidate_report_sources).parameters) == ("inputs",)
    assert I2cPullupCandidateReportSourceScan.model_fields["candidates"].is_required()
    assert tuple(signature(capture_i2c_pullup_candidate_report_source_scan).parameters) == (
        "candidates",
        "coverage",
        "netlist_sha256",
    )
    assert tuple(signature(i2c_pullup_candidates_from_report_source_scan).parameters) == (
        "source_scan",
    )


def test_scan_is_a_reconciliation_evidence_field_and_source_test_owner() -> None:
    change = DesignLintReportEvidenceChange(
        report_field="i2c_pullup_candidate_scan",
        baseline_sha256="a" * 64,
        current_sha256="b" * 64,
    )
    assert change.report_field == "i2c_pullup_candidate_scan"

    source_map = tomllib.loads((REPOSITORY / "quality-gates.toml").read_text(encoding="utf-8"))
    relationships = {
        item["source"]: set(item["tests"])
        for item in source_map["checks"]["source_test_coverage"]["relationships"]
    }
    expected_routes = {
        "kicad_tooling/hwrepo/design_lint_i2c_pullup_candidate_evidence.py": {
            "tests/test_design_lint_report_i2c_pullup_source.py",
            "tests/test_i2c_pullup_heuristic_coverage.py",
        },
        "kicad_tooling/hwrepo/design_lint_i2c_pullup_candidates.py": {
            "tests/test_design_lint_report_i2c_pullup_source.py",
            "tests/test_i2c_pullup_heuristic_coverage.py",
        },
        "kicad_tooling/hwrepo/i2c_pullup_report_source_models.py": {
            "tests/test_design_lint_report_i2c_pullup_source.py",
            "tests/test_design_lint_architecture_i2c_pullup_report.py",
        },
        "kicad_tooling/hwrepo/design_lint_i2c_pullup_report_source_projection.py": {
            "tests/test_design_lint_report_i2c_pullup_source.py",
            "tests/test_design_lint_architecture_i2c_pullup_report.py",
        },
        "kicad_tooling/hwrepo/design_lint_report_i2c_pullup_validation.py": {
            "tests/test_design_lint_report_i2c_pullup_source.py",
            "tests/test_design_lint_architecture_i2c_pullup_report.py",
            "tests/test_design_lint_architecture_report_validation.py",
        },
    }
    for owner, expected_tests in expected_routes.items():
        assert owner in relationships
        assert expected_tests <= relationships[owner]
