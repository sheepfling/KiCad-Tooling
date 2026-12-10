"""Guard report evidence validation owners and orchestration imports."""

from __future__ import annotations

import ast
import json
import tomllib

import pytest

from kicad_tooling.hwrepo.design_lint_catalog import rule_catalog
from tests.design_lint_fixture_reachability import (
    fixture_module_path,
    implementation_source_path,
    rule_fixture_references,
)
from tests.lint_architecture_support import (
    HWREPO,
    IMPLEMENTATION_MAX_LINES,
    REPO_ROOT,
    TESTS,
    line_count,
)

pytestmark = [pytest.mark.architecture, pytest.mark.design_lint, pytest.mark.evidence_lint]


def test_crystal_and_return_report_checks_have_focused_owners() -> None:
    owners = {
        "design_lint_report_crystal_validation.py": "validate_crystal_network_findings",
        "design_lint_report_return_distribution_validation.py": (
            "validate_return_distribution_findings"
        ),
        "design_lint_report_regulator_validation.py": "validate_regulator_feedback_findings",
        "design_lint_report_rc_filter_validation.py": "validate_rc_filter_findings",
        "design_lint_report_protection_validation.py": "validate_external_protection_findings",
        "design_lint_report_signal_divider_validation.py": "validate_signal_divider_findings",
        "design_lint_report_i2c_address_validation.py": "validate_i2c_address_findings",
        "design_lint_report_pcb_rf_antenna_validation.py": "validate_pcb_rf_antenna_findings",
        "design_lint_report_pcb_thermal_pad_scope_validation.py": (
            "validate_pcb_thermal_pad_scope_report_sources"
        ),
        "design_lint_report_connector_scope_singleton_validation.py": (
            "validate_connector_scope_singleton_report_evidence"
        ),
    }
    for module_name, function_name in owners.items():
        path = HWREPO / module_name
        tree = ast.parse(path.read_text(encoding="utf-8"), filename=path.name)
        assert line_count(path) < IMPLEMENTATION_MAX_LINES
        assert any(
            isinstance(node, ast.FunctionDef) and node.name == function_name for node in tree.body
        )

    orchestrator = (HWREPO / "design_lint_report_evidence_validation.py").read_text(
        encoding="utf-8"
    )
    assert (
        "from .design_lint_report_crystal_validation import validate_crystal_network_findings"
        in orchestrator
    )
    assert "from .design_lint_report_return_distribution_validation import (" in orchestrator
    assert (
        "from .design_lint_report_rc_filter_validation import validate_rc_filter_findings"
        in orchestrator
    )
    assert (
        "from .design_lint_report_protection_validation import "
        "validate_external_protection_findings"
    ) in orchestrator
    assert (
        "from .design_lint_report_signal_divider_validation import "
        "validate_signal_divider_findings" in orchestrator
    )
    assert (
        "from .design_lint_report_i2c_address_validation import "
        "validate_i2c_address_findings" in orchestrator
    )
    assert "from .design_lint_report_pcb_rf_antenna_validation import (" in orchestrator
    assert "validate_connector_scope_singleton_report_evidence_if_present(inputs)" in orchestrator
    power_coordinator = (HWREPO / "design_lint_report_power_validation.py").read_text(
        encoding="utf-8"
    )
    assert (
        "from .design_lint_report_regulator_validation import "
        "validate_regulator_feedback_findings" in power_coordinator
    )
    source_replay = (HWREPO / "design_lint_report_source_replay_model.py").read_text(
        encoding="utf-8"
    )
    assert "from .design_lint_report_pcb_thermal_pad_scope_validation import (" in source_replay
    assert "validate_pcb_thermal_pad_scope_report_sources(" in source_replay


@pytest.mark.pcb_lint
def test_thermal_pad_report_reuses_the_shared_netlist_scan() -> None:
    source_path = HWREPO / "design_lint_pcb_thermal_pad_scope_report_sources.py"
    source = source_path.read_text(encoding="utf-8")
    assert line_count(source_path) < IMPLEMENTATION_MAX_LINES
    assert "NetlistCandidateReportSourceScan" in source
    assert "thermal_pad_scope_candidates_from_report_source" in source

    model_path = HWREPO / "pcb_thermal_pad_scope_report_source_models.py"
    model = model_path.read_text(encoding="utf-8")
    assert line_count(model_path) < IMPLEMENTATION_MAX_LINES
    assert "observed_netlist" not in model
    assert "project_manifest_sha256" in model
    assert "thermal_via_map_sha256" in model


@pytest.mark.power_lint
def test_regulator_report_replay_uses_the_live_candidate_owner() -> None:
    owner = (HWREPO / "design_lint_report_regulator_validation.py").read_text(encoding="utf-8")
    assert "from .design_lint_regulator_candidates import regulator_feedback_candidates" in owner
    assert "validate_report_candidate_projection(" in owner
    assert "regulator_feedback_candidates(coverage)" in owner
    validation = (HWREPO / "design_lint_report_power_validation.py").read_text(encoding="utf-8")
    assert "require_candidate_projection=report_schema_is_at_least(inputs.schema_version, 41)" in (
        validation
    )


@pytest.mark.interface_lint
def test_signal_divider_report_replay_uses_the_live_candidate_owner() -> None:
    owner = (HWREPO / "design_lint_report_signal_divider_validation.py").read_text(encoding="utf-8")
    assert "signal_divider_candidates(coverage)" in owner
    assert "validate_report_candidate_projection(" in owner
    assert "report_schema_is_at_least(schema_version, 42)" in owner
    validation = (HWREPO / "design_lint_report_evidence_validation.py").read_text(encoding="utf-8")
    assert "schema_version=finding_context.schema_version" in validation


@pytest.mark.component_lint
def test_rc_filter_report_replay_uses_the_live_candidate_owner() -> None:
    owner = (HWREPO / "design_lint_report_rc_filter_validation.py").read_text(encoding="utf-8")
    assert "rc_filter_candidates(coverage)" in owner
    assert "validate_report_candidate_projection(" in owner
    assert "report_schema_is_at_least(schema_version, 43)" in owner
    validation = (HWREPO / "design_lint_report_evidence_validation.py").read_text(encoding="utf-8")
    assert "schema_version=finding_context.schema_version" in validation


@pytest.mark.component_lint
def test_crystal_report_replay_uses_the_live_candidate_owner() -> None:
    owner = (HWREPO / "design_lint_report_crystal_validation.py").read_text(encoding="utf-8")
    assert "crystal_network_candidates(coverage)" in owner
    assert "validate_report_candidate_projection(" in owner
    assert "report_schema_is_at_least(schema_version, 43)" in owner
    validation = (HWREPO / "design_lint_report_evidence_validation.py").read_text(encoding="utf-8")
    assert "schema_version=finding_context.schema_version" in validation


@pytest.mark.pcb_lint
def test_pcb_inventory_report_replay_uses_the_live_candidate_owner() -> None:
    owner_path = HWREPO / "design_lint_report_pcb_inventory_validation.py"
    owner = owner_path.read_text(encoding="utf-8")
    assert line_count(owner_path) < IMPLEMENTATION_MAX_LINES
    assert "scan_pcb_inventory_candidates(coverage)" in owner
    assert "validate_report_candidate_projection(" in owner
    assert "report_schema_is_at_least(schema_version, 44)" in owner

    coordinator_path = HWREPO / "design_lint_report_evidence_validation.py"
    coordinator = coordinator_path.read_text(encoding="utf-8")
    assert line_count(coordinator_path) < IMPLEMENTATION_MAX_LINES
    assert "validate_pcb_inventory_report_findings(" in coordinator


@pytest.mark.pcb_lint
def test_pcb_measurement_report_replay_uses_the_live_candidate_owner() -> None:
    owner_path = HWREPO / "design_lint_report_pcb_measurement_validation.py"
    owner = owner_path.read_text(encoding="utf-8")
    assert line_count(owner_path) < IMPLEMENTATION_MAX_LINES
    assert "pcb_measurement_coverage_candidates(" in owner
    assert "validate_report_candidate_projection(" in owner
    assert "report_schema_is_at_least(schema_version, 55)" in owner

    candidate_path = HWREPO / "design_lint_pcb_measurement_candidates.py"
    candidate_owner = candidate_path.read_text(encoding="utf-8")
    assert "def pcb_measurement_coverage_candidates(" in candidate_owner

    evidence_owner = (HWREPO / "design_lint_report_evidence_validation.py").read_text(
        encoding="utf-8"
    )
    assert "validate_pcb_measurement_findings(" in evidence_owner
    typed_group_path = HWREPO / "design_lint_report_pcb_coverage_evidence.py"
    assert line_count(typed_group_path) < IMPLEMENTATION_MAX_LINES
    typed_group = typed_group_path.read_text(encoding="utf-8")
    assert "class PcbCoverageEvidence:" in typed_group
    assert "class PcbCoverageReportSource(Protocol):" in typed_group
    validation_model = (HWREPO / "design_lint_report_validation_model.py").read_text(
        encoding="utf-8"
    )
    assert "pcb_coverage=pcb_coverage_evidence_from_report(self)" in validation_model


@pytest.mark.pcb_lint
def test_pcb_switching_loop_report_replay_uses_typed_live_candidate_owner() -> None:
    validator_path = HWREPO / "design_lint_report_pcb_switching_loop_validation.py"
    validator = validator_path.read_text(encoding="utf-8")
    assert line_count(validator_path) < IMPLEMENTATION_MAX_LINES
    assert "pcb_requirement_coverage_candidates(" in validator
    assert "pcb_switching_loop_coverage=pcb_switching_loop" in validator
    assert "validate_report_candidate_projection(" in validator
    assert "report_schema_is_at_least(schema_version, 60)" in validator

    typed_group_path = HWREPO / "design_lint_report_pcb_coverage_evidence.py"
    assert line_count(typed_group_path) < IMPLEMENTATION_MAX_LINES
    typed_group = typed_group_path.read_text(encoding="utf-8")
    assert "switching_loop: PcbSwitchingLoopCoverageReport" in typed_group
    assert "pcb_switching_loop: PcbSwitchingLoopCoverageReport" in typed_group
    assert "switching_loop=report.pcb_switching_loop" in typed_group

    dispatcher = (HWREPO / "design_lint_report_evidence_validation.py").read_text(encoding="utf-8")
    assert "validate_pcb_switching_loop_findings(" in dispatcher
    assert "pcb_switching_loop=coverage.switching_loop" in dispatcher
    validation_model = (HWREPO / "design_lint_report_validation_model.py").read_text(
        encoding="utf-8"
    )
    assert "pcb_coverage=pcb_coverage_evidence_from_report(self)" in validation_model

    status = (HWREPO / "design_lint_report_status_validation.py").read_text(encoding="utf-8")
    assert 'CURRENT_DESIGN_LINT_REPORT_SCHEMA_VERSION: Final = "60"' in status


@pytest.mark.pcb_lint
def test_pcb_drc_requirement_report_replay_uses_typed_live_candidate_owner() -> None:
    validator_path = HWREPO / "design_lint_report_pcb_drc_rule_coverage_validation.py"
    validator = validator_path.read_text(encoding="utf-8")
    assert line_count(validator_path) < IMPLEMENTATION_MAX_LINES
    assert "pcb_requirement_coverage_candidates(" in validator
    assert "pcb_differential_pair_coverage=coverage.differential_pair" in validator
    assert "pcb_signal_path_coverage=coverage.signal_path" in validator
    assert "validate_report_candidate_projection(" in validator
    assert "report_schema_is_at_least(schema_version, 60)" in validator

    typed_group_path = HWREPO / "design_lint_report_pcb_drc_rule_coverage_evidence.py"
    assert line_count(typed_group_path) < IMPLEMENTATION_MAX_LINES
    typed_group = typed_group_path.read_text(encoding="utf-8")
    assert "class PcbDrcRuleCoverageEvidence:" in typed_group
    assert "class PcbDrcRuleCoverageReportSource(Protocol):" in typed_group

    dispatcher = (HWREPO / "design_lint_report_evidence_validation.py").read_text(encoding="utf-8")
    assert "validate_pcb_drc_rule_coverage_findings(" in dispatcher
    assert "coverage=inputs.pcb_drc_rule_coverage" in dispatcher
    validation_model = (HWREPO / "design_lint_report_validation_model.py").read_text(
        encoding="utf-8"
    )
    assert "pcb_drc_rule_coverage=pcb_drc_rule_coverage_evidence_from_report(self)" in (
        validation_model
    )


@pytest.mark.connector_lint
def test_connector_scope_report_replay_has_a_typed_source_owner() -> None:
    source_path = HWREPO / "design_lint_connector_scope_singleton_report_sources.py"
    source = source_path.read_text(encoding="utf-8")
    assert line_count(source_path) < IMPLEMENTATION_MAX_LINES
    assert "connector_scope_singleton_candidates(" in source
    assert "capture_connector_scope_singleton_report_source_scan(" in source

    model_path = HWREPO / "connector_scope_singleton_report_source_models.py"
    assert line_count(model_path) < IMPLEMENTATION_MAX_LINES

    validator_path = HWREPO / "design_lint_report_connector_scope_singleton_validation.py"
    validator = validator_path.read_text(encoding="utf-8")
    assert line_count(validator_path) < IMPLEMENTATION_MAX_LINES
    assert "report_schema_is_at_least(schema_version, 56)" in validator
    assert "connector_scope_singleton_candidates_from_report_source" in validator


def test_connector_return_report_evidence_has_a_projection_owner() -> None:
    owner_path = HWREPO / "design_lint_report_connector_return_evidence.py"
    owner = owner_path.read_text(encoding="utf-8")
    assert line_count(owner_path) < IMPLEMENTATION_MAX_LINES
    assert "class ConnectorReturnCoverageEvidence:" in owner
    assert "def connector_return_coverage_evidence_from_report(" in owner

    validation_model = (HWREPO / "design_lint_report_validation_model.py").read_text(
        encoding="utf-8"
    )
    assert "connector_return=connector_return_coverage_evidence_from_report(self)" in (
        validation_model
    )


@pytest.mark.interface_lint
def test_protection_and_signal_divider_owners_map_catalog_fixtures_and_report_routes() -> None:
    route_tests = {
        "kicad_tooling/hwrepo/external_protection.py": {
            "tests/test_design_lint_architecture_external_protection_models.py",
            "tests/test_external_protection_coverage_binding.py",
            "tests/test_external_protection_finding_binding.py",
        },
        "kicad_tooling/hwrepo/signal_dividers.py": {
            "tests/test_design_lint_architecture_signal_divider.py",
            "tests/test_signal_divider_candidate_evidence.py",
            "tests/test_signal_divider_contract.py",
        },
    }
    selected_rule_ids = {
        "protection.unreviewed_interface_pin",
        "protection.mapped_device_mismatch",
        "interface.signal_divider_input_range_mismatch",
    }
    catalog = rule_catalog(theme="interfaces", status="active")
    rules = tuple(rule for rule in catalog.rules if rule.rule_id in selected_rule_ids)
    assert {rule.rule_id for rule in rules} == selected_rule_ids

    expected: dict[str, set[str]] = {}
    unresolved: list[str] = []
    architecture_test = (
        (REPO_ROOT / "tests/test_design_lint_architecture_report_evidence_owners.py")
        .relative_to(REPO_ROOT)
        .as_posix()
    )
    for rule in rules:
        owner = implementation_source_path(rule.implementation_owner)
        expected.setdefault(owner, set()).update(route_tests[owner] | {architecture_test})
        for reference in rule_fixture_references(rule):
            module = fixture_module_path(reference)
            if module is None:
                unresolved.append(reference)
            else:
                expected[owner].add(module.relative_to(REPO_ROOT).as_posix())

    config = tomllib.loads((REPO_ROOT / "quality-gates.toml").read_text(encoding="utf-8"))
    rows = config["checks"]["source_test_coverage"]["relationships"]
    mapped = {item["source"]: set(item["tests"]) for item in rows}
    assert len(mapped) == len(rows), "source/test map sources must be unique"
    missing = {
        owner: sorted(tests - mapped.get(owner, set()))
        for owner, tests in expected.items()
        if tests - mapped.get(owner, set())
    }

    assert not unresolved, f"Active interface fixtures must resolve: {unresolved}"
    assert not missing, f"Protection and signal-divider routes are incomplete: {missing}"
    evidence_validation = (HWREPO / "design_lint_report_evidence_validation.py").read_text(
        encoding="utf-8"
    )
    assert (
        "from .design_lint_report_connector_return_evidence import ConnectorReturnCoverageEvidence"
        in (evidence_validation)
    )


def test_rc_filter_evidence_route_has_bounded_owners_and_regressions() -> None:
    ceilings = json.loads(
        (REPO_ROOT / "tests" / "python_module_line_ceilings.json").read_text(encoding="utf-8")
    )["ceilings"]
    for module_name in (
        "design_lint_rc_filter_candidate_evidence.py",
        "design_lint_rc_filter_candidates.py",
        "design_lint_report_evidence_validation.py",
        "design_lint_report_rc_filter_validation.py",
        "design_lint_report_i2c_address_validation.py",
        "rc_filter_models.py",
    ):
        owner_path = HWREPO / module_name
        relative_path = owner_path.relative_to(REPO_ROOT).as_posix()
        if relative_path in ceilings:
            assert line_count(owner_path) <= ceilings[relative_path]
        else:
            assert line_count(owner_path) < IMPLEMENTATION_MAX_LINES
    assert line_count(TESTS / "test_rc_filter_candidate_evidence.py") < IMPLEMENTATION_MAX_LINES
    assert line_count(TESTS / "test_i2c_address_report_binding.py") < IMPLEMENTATION_MAX_LINES
