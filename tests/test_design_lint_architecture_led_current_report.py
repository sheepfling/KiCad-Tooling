"""Architecture contract for the mapped LED saved-report route."""

from __future__ import annotations

import tomllib
from dataclasses import fields
from inspect import signature
from typing import get_type_hints

import pytest

from kicad_tooling.hwrepo.design_lint_led_current_report_sources import (
    capture_led_current_range_report_source_scan,
    led_current_range_candidates_from_report_source_scan,
)
from kicad_tooling.hwrepo.design_lint_report_evidence_validation import (
    SourceBoundEvidenceValidationInput,
)
from kicad_tooling.hwrepo.design_lint_report_led_current_validation import (
    LedCurrentReportValidationInput,
    validate_led_current_report_sources,
)
from kicad_tooling.hwrepo.design_lint_report_models import DesignLintReport
from kicad_tooling.hwrepo.design_lint_report_status_validation import (
    CURRENT_DESIGN_LINT_REPORT_SCHEMA_VERSION,
)
from kicad_tooling.hwrepo.led_current_range_report_source_models import (
    LedCurrentRangeCandidateReportSourceScan,
)
from tests.lint_architecture_support import REPO_ROOT, line_count

pytestmark = [
    pytest.mark.design_lint,
    pytest.mark.component_lint,
    pytest.mark.evidence_lint,
    pytest.mark.architecture,
]

FUNCTIONAL_TEST = "tests/test_design_lint_report_led_current_source.py"
ARCHITECTURE_TEST = "tests/test_design_lint_architecture_led_current_report.py"


def test_led_current_source_route_has_focused_typed_owners() -> None:
    owners = (
        "kicad_tooling/hwrepo/led_current_range_report_source_models.py",
        "kicad_tooling/hwrepo/design_lint_led_current_report_sources.py",
        "kicad_tooling/hwrepo/design_lint_report_led_current_validation.py",
    )
    assert all(line_count(REPO_ROOT / path) < 500 for path in owners)
    assert LedCurrentRangeCandidateReportSourceScan.model_fields["led_map"].is_required()
    assert LedCurrentRangeCandidateReportSourceScan.model_fields["observed_netlist"].is_required()
    assert LedCurrentRangeCandidateReportSourceScan.model_fields["map_sha256"].is_required()
    assert LedCurrentRangeCandidateReportSourceScan.model_fields["netlist_sha256"].is_required()
    assert LedCurrentRangeCandidateReportSourceScan.model_fields["requirement_count"].is_required()
    assert tuple(field.name for field in fields(LedCurrentReportValidationInput)) == (
        "findings",
        "source_scan",
        "mapped_check_runs",
        "report_netlist_sha256",
        "schema_version",
        "findings_complete",
    )
    assert get_type_hints(validate_led_current_report_sources)["inputs"] is (
        LedCurrentReportValidationInput
    )
    assert tuple(signature(validate_led_current_report_sources).parameters) == ("inputs",)
    assert tuple(signature(capture_led_current_range_report_source_scan).parameters) == (
        "candidates",
        "mapped_check_runs",
        "report_netlist_sha256",
        "led_map",
        "observed_netlist",
    )
    assert tuple(signature(led_current_range_candidates_from_report_source_scan).parameters) == (
        "source_scan",
    )
    assert "led_current_range_candidate_source_scan" in DesignLintReport.model_fields
    assert CURRENT_DESIGN_LINT_REPORT_SCHEMA_VERSION == "60"


def test_alphus_source_test_map_covers_each_report_route_owner() -> None:
    source_map = tomllib.loads((REPO_ROOT / "quality-gates.toml").read_text(encoding="utf-8"))
    relationships = {
        item["source"]: set(item["tests"])
        for item in source_map["checks"]["source_test_coverage"]["relationships"]
    }
    owners = (
        "kicad_tooling/hwrepo/led_current_range_report_source_models.py",
        "kicad_tooling/hwrepo/design_lint_led_current_report_sources.py",
        "kicad_tooling/hwrepo/design_lint_report_led_current_validation.py",
    )
    for owner in owners:
        assert {FUNCTIONAL_TEST, ARCHITECTURE_TEST} <= relationships[owner]


def test_source_bound_dispatch_routes_led_current_to_its_component_owner() -> None:
    source = (
        REPO_ROOT / "kicad_tooling/hwrepo/design_lint_report_evidence_validation.py"
    ).read_text(encoding="utf-8")
    assert "from .design_lint_report_led_current_validation import" in source
    assert "validate_led_current_report_sources(" in source
    assert "led_current_source_scan" in SourceBoundEvidenceValidationInput.__dataclass_fields__
