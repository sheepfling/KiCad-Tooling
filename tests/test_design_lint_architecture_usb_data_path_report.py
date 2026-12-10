"""Architecture contract for the mapped USB saved-report route."""

from __future__ import annotations

import tomllib
from dataclasses import fields
from inspect import signature
from typing import get_args

import pytest

from kicad_tooling.hwrepo.design_lint_catalog import rule_catalog
from kicad_tooling.hwrepo.design_lint_evaluation_types import DesignLintEvaluationCandidates
from kicad_tooling.hwrepo.design_lint_mapped_topology_models import (
    DesignLintMappedCheckRun,
    MappedTopologyRuleId,
)
from kicad_tooling.hwrepo.design_lint_report_mapped_check_validation import (
    validate_mapped_check_runs,
)
from kicad_tooling.hwrepo.design_lint_report_models import DesignLintReport
from kicad_tooling.hwrepo.design_lint_report_status_validation import (
    CURRENT_DESIGN_LINT_REPORT_SCHEMA_VERSION,
    ReportSchemaVersion,
)
from kicad_tooling.hwrepo.design_lint_report_usb_data_path_validation import (
    UsbDataPathReportValidationInput,
    validate_usb_data_path_report_sources,
)
from kicad_tooling.hwrepo.design_lint_usb_data_path_report_sources import (
    attach_usb_data_path_report_source_scan,
    capture_usb_data_path_report_source_scan,
    usb_data_path_candidates_from_report_source_scan,
)
from kicad_tooling.hwrepo.usb_data_path_report_source_models import (
    UsbDataPathCandidateReportSourceScan,
)
from tests.design_lint_fixture_reachability import (
    fixture_module_path,
    implementation_source_path,
    rule_fixture_references,
)
from tests.lint_architecture_support import IMPLEMENTATION_MAX_LINES, REPO_ROOT, line_count

pytestmark = [
    pytest.mark.architecture,
    pytest.mark.design_lint,
    pytest.mark.interface_lint,
    pytest.mark.evidence_lint,
]

FUNCTIONAL_TEST = "tests/test_design_lint_report_usb_data_path_source.py"
ARCHITECTURE_TEST = "tests/test_design_lint_architecture_usb_data_path_report.py"


def test_usb_report_route_has_cohesive_typed_owners() -> None:
    owners = (
        "kicad_tooling/hwrepo/usb_data_path_report_source_models.py",
        "kicad_tooling/hwrepo/design_lint_usb_data_path_report_sources.py",
        "kicad_tooling/hwrepo/design_lint_report_usb_data_path_validation.py",
        "kicad_tooling/hwrepo/design_lint_report_mapped_check_validation.py",
    )
    assert all(line_count(REPO_ROOT / path) < IMPLEMENTATION_MAX_LINES for path in owners)
    assert UsbDataPathCandidateReportSourceScan.model_fields["authored_map"].is_required()
    assert UsbDataPathCandidateReportSourceScan.model_fields["observed_netlist"].is_required()
    assert UsbDataPathCandidateReportSourceScan.model_fields["map_sha256"].is_required()
    assert UsbDataPathCandidateReportSourceScan.model_fields["netlist_sha256"].is_required()
    assert UsbDataPathCandidateReportSourceScan.model_fields["requirement_count"].is_required()
    assert UsbDataPathCandidateReportSourceScan in get_args(
        DesignLintMappedCheckRun.model_fields["usb_data_path_candidate_source_scan"].annotation
    )
    assert DesignLintMappedCheckRun in get_args(
        DesignLintReport.model_fields["mapped_check_runs"].annotation
    )
    assert "bus.usb_data_path_mismatch" in get_args(MappedTopologyRuleId)
    assert CURRENT_DESIGN_LINT_REPORT_SCHEMA_VERSION == "60"
    assert "54" in get_args(ReportSchemaVersion)
    assert tuple(field.name for field in fields(UsbDataPathReportValidationInput)) == (
        "findings",
        "mapped_check_runs",
        "report_netlist_sha256",
        "schema_version",
        "findings_complete",
    )
    assert tuple(signature(validate_usb_data_path_report_sources).parameters) == ("inputs",)
    assert tuple(signature(validate_mapped_check_runs).parameters) == (
        "runs",
        "report_netlist_sha256",
        "findings",
        "schema_version",
        "findings_complete",
    )
    assert tuple(signature(capture_usb_data_path_report_source_scan).parameters) == (
        "candidates",
        "mapped_check_runs",
        "report_netlist_sha256",
        "usb_data_path",
        "observed_netlist",
    )
    assert tuple(signature(attach_usb_data_path_report_source_scan).parameters) == (
        "mapped_check_runs",
        "candidates",
        "report_netlist_sha256",
        "usb_data_path",
        "observed_netlist",
    )
    assert tuple(signature(usb_data_path_candidates_from_report_source_scan).parameters) == (
        "source_scan",
    )
    assert "mapped_check_runs" in DesignLintEvaluationCandidates.__dataclass_fields__


def test_mapped_check_validation_is_owned_outside_the_shared_dispatcher() -> None:
    dispatcher = (
        REPO_ROOT / "kicad_tooling/hwrepo/design_lint_report_evidence_validation.py"
    ).read_text(encoding="utf-8")
    owner = (
        REPO_ROOT / "kicad_tooling/hwrepo/design_lint_report_mapped_check_validation.py"
    ).read_text(encoding="utf-8")
    assert "validate_mapped_check_runs as _validate_mapped_check_runs_shared" in dispatcher
    assert "def validate_mapped_check_runs(" in owner
    assert "validate_usb_data_path_report_sources(" in owner
    assert line_count(
        REPO_ROOT / "kicad_tooling/hwrepo/design_lint_report_evidence_validation.py"
    ) < (IMPLEMENTATION_MAX_LINES)


def test_alphus_source_test_map_covers_each_route_owner() -> None:
    source_map = tomllib.loads((REPO_ROOT / "quality-gates.toml").read_text(encoding="utf-8"))
    relationships = {
        item["source"]: set(item["tests"])
        for item in source_map["checks"]["source_test_coverage"]["relationships"]
    }
    owners = (
        "kicad_tooling/hwrepo/usb_data_path_report_source_models.py",
        "kicad_tooling/hwrepo/design_lint_usb_data_path_report_sources.py",
        "kicad_tooling/hwrepo/design_lint_report_usb_data_path_validation.py",
        "kicad_tooling/hwrepo/design_lint_report_mapped_check_validation.py",
        "kicad_tooling/hwrepo/design_lint_mapped_topology_models.py",
        "kicad_tooling/hwrepo/design_lint_evaluation_candidates.py",
        "kicad_tooling/hwrepo/design_lint_report_evidence_validation.py",
        "kicad_tooling/hwrepo/design_lint_report_status_validation.py",
        "kicad_tooling/hwrepo/usb_data_paths.py",
    )
    for owner in owners:
        assert {FUNCTIONAL_TEST, ARCHITECTURE_TEST} <= relationships[owner]


def test_usb_data_path_predicate_owner_maps_catalog_fixtures_and_replay() -> None:
    catalog = rule_catalog(theme="interfaces", status="active")
    rules = tuple(rule for rule in catalog.rules if rule.rule_id == "bus.usb_data_path_mismatch")
    assert len(rules) == 1
    rule = rules[0]
    owner = implementation_source_path(rule.implementation_owner)
    assert owner == "kicad_tooling/hwrepo/usb_data_paths.py"

    fixture_modules: set[str] = set()
    unresolved: list[str] = []
    for reference in rule_fixture_references(rule):
        module = fixture_module_path(reference)
        if module is None:
            unresolved.append(reference)
        else:
            fixture_modules.add(module.relative_to(REPO_ROOT).as_posix())

    policy = tomllib.loads((REPO_ROOT / "quality-gates.toml").read_text(encoding="utf-8"))
    rows = policy["checks"]["source_test_coverage"]["relationships"]
    mapped = {item["source"]: set(item["tests"]) for item in rows}
    assert len(mapped) == len(rows), "source/test map sources must be unique"
    expected = fixture_modules | {FUNCTIONAL_TEST, ARCHITECTURE_TEST}

    assert not unresolved, f"USB data-path fixtures must resolve: {unresolved}"
    assert expected <= mapped.get(owner, set())
