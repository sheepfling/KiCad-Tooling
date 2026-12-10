"""Production electrical policy requires an explicit pin-relationship assessment."""

from __future__ import annotations

import shutil
from pathlib import Path

import pytest

from kicad_tooling.hwrepo.contracts import read_model, write_model
from kicad_tooling.hwrepo.electrical import pending_sections, policy_issues, selected_config
from kicad_tooling.hwrepo.electrical_runner import analyze
from kicad_tooling.hwrepo.models import (
    PinConnectivityAnalysis,
    PinRelationshipRule,
    ProjectManifest,
)
from tests.electrical_simulation_support import ISLAND, NA, PROJECT, install_fixture
from tests.support import commit_test_baseline, initialize_git, reference_root

pytestmark = [
    pytest.mark.design_lint,
    pytest.mark.connector_lint,
    pytest.mark.evidence_lint,
    pytest.mark.return_path_lint,
    pytest.mark.template_checkout,
]


def _synthetic_repository(tmp_path: Path) -> Path:
    root = tmp_path / "repository"
    shutil.copytree(reference_root(), root)
    initialize_git(root)
    commit_test_baseline(root)
    return root


def _production_project(root: Path) -> None:
    manifest_path = root / ISLAND / "project.json"
    manifest = read_model(manifest_path, ProjectManifest)
    write_model(
        manifest_path,
        manifest.model_copy(update={"assurance_profile": "production", "status": "engineering"}),
    )


def test_production_project_without_electrical_contract_has_pin_coverage_gap(
    tmp_path: Path,
) -> None:
    root = _synthetic_repository(tmp_path)
    training_config = selected_config(root, PROJECT)
    assert not policy_issues(root, training_config)
    assert analyze(root, PROJECT).status == "NOT_CONFIGURED"

    _production_project(root)
    production_config = selected_config(root, PROJECT)
    issues = policy_issues(root, production_config)
    report = analyze(root, PROJECT)

    assert any("electrical contract" in issue and "pin_connectivity" in issue for issue in issues)
    assert report.status == "FAIL"
    check = next(row for row in report.checks if row.id == "pin-connectivity")
    assert check.status == "NOT_CONFIGURED"
    coverage_check = next(
        row for row in report.checks if row.id == "pin-connectivity/connector-coverage"
    )
    assert coverage_check.status == "NOT_CONFIGURED"


def test_production_report_fails_when_pin_relationship_assessment_is_omitted(
    tmp_path: Path,
) -> None:
    root = _synthetic_repository(tmp_path)
    _production_project(root)
    contract = install_fixture(root).model_copy(
        update={
            "grounding": NA,
            "power": NA,
            "high_frequency": NA,
            "pin_connectivity": None,
        }
    )
    write_model(root / ISLAND / "tests/electrical.json", contract)

    production_config = selected_config(root, PROJECT)
    issues = policy_issues(root, production_config)
    assert pending_sections(contract, project_config=production_config) == ("pin_connectivity",)
    report = analyze(root, PROJECT)

    assert any("pin_connectivity" in issue for issue in issues)
    assert report.status == "FAIL"
    check = next((row for row in report.checks if row.id == "pin-connectivity"), None)
    assert check is not None, report.model_dump_json(indent=2)
    assert check.status == "NOT_CONFIGURED"
    assert "explicit not_applicable review" in check.detail

    reviewed = contract.model_copy(update={"pin_connectivity": NA})
    write_model(root / ISLAND / "tests/electrical.json", reviewed)
    reviewed_report = analyze(root, PROJECT)
    reviewed_check = next(row for row in reviewed_report.checks if row.id == "pin-connectivity")
    reviewed_coverage = next(
        row for row in reviewed_report.checks if row.id == "pin-connectivity/connector-coverage"
    )
    assert reviewed_report.status == "PASS"
    assert reviewed_check.status == "NOT_APPLICABLE"
    assert reviewed_coverage.status == "NOT_APPLICABLE"


def test_production_scope_rejects_partial_coverage_and_requires_source_evidence(
    tmp_path: Path,
) -> None:
    root = _synthetic_repository(tmp_path)
    _production_project(root)
    contract = install_fixture(root).model_copy(
        update={
            "pin_connectivity": PinConnectivityAnalysis(
                basis="Synthetic required connector pinout review.",
                rules=(
                    PinRelationshipRule(
                        id="return-pins",
                        basis="Two reviewed external return contacts share one domain.",
                        topology="common_net",
                        pins=("J1.7", "J2.7"),
                    ),
                ),
            )
        }
    )
    write_model(root / ISLAND / "tests/electrical.json", contract)
    production_config = selected_config(root, PROJECT)

    assert "pin_connectivity.connector_coverage" in pending_sections(
        contract, project_config=production_config
    )
    issues = policy_issues(root, production_config)
    assert any("all_reviewed_connector_pins" in issue for issue in issues)
    incomplete_scope_report = analyze(root, PROJECT)
    incomplete_scope_coverage = next(
        row
        for row in incomplete_scope_report.checks
        if row.id == "pin-connectivity/connector-coverage"
    )
    assert incomplete_scope_report.status == "FAIL"
    assert incomplete_scope_coverage.status == "NOT_CONFIGURED"
    assert "requires scope all_reviewed_connector_pins" in incomplete_scope_coverage.detail

    complete_scope = contract.model_copy(
        update={
            "pin_connectivity": contract.pin_connectivity.model_copy(
                update={"scope": "all_reviewed_connector_pins"}
            )
        }
    )
    assert "pin_connectivity.connector_coverage" not in pending_sections(
        complete_scope, project_config=production_config
    )
    write_model(root / ISLAND / "tests/electrical.json", complete_scope)

    report = analyze(root, PROJECT)

    coverage_check = next(
        row for row in report.checks if row.id == "pin-connectivity/connector-coverage"
    )
    assert coverage_check.status == "FAIL"
    assert "No current source-bound netlist" in coverage_check.detail
