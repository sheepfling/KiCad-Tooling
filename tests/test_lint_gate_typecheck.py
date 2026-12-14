"""Focused CI typecheck-scope and prerelease tag-selection tests."""

from __future__ import annotations

import sys
from pathlib import Path
from unittest.mock import Mock

import pytest

from kicad_tooling.ci_typecheck import pyright_command, validate_typecheck_paths
from kicad_tooling.hwrepo.design_lint_catalog import rule_catalog
from kicad_tooling.lint_gate_typecheck import (
    RULE_GATE_TYPECHECK_PATHS,
    implementation_paths_by_rule,
    typecheck_paths_for_area,
    typecheck_paths_for_rule,
)
from scripts import ci
from scripts.lint_gate_scope import (
    LINT_AREAS,
    parse_tag_message,
    read_message_scope,
    write_github_scope,
)

pytestmark = pytest.mark.ci_lint


def test_rule_scope_contains_catalog_owner_and_shared_gate_modules() -> None:
    rule_id = "bus.serial_peer_voltage_review"
    paths = typecheck_paths_for_rule(rule_id)

    assert set(implementation_paths_by_rule()[rule_id]) <= set(paths)
    assert set(RULE_GATE_TYPECHECK_PATHS) <= set(paths)
    assert paths == tuple(sorted(set(paths)))


@pytest.mark.design_lint
@pytest.mark.interface_lint
@pytest.mark.rule_gate_integrity
@pytest.mark.parametrize("rule_id", ("bus.i2c_address_mismatch", "bus.i2c_address_collision"))
def test_i2c_address_rule_scope_checks_native_fixture_service(rule_id: str) -> None:
    paths = set(typecheck_paths_for_rule(rule_id))

    assert "kicad_tooling/ci_hosted_i2c_address_review.py" in paths


@pytest.mark.design_lint
@pytest.mark.component_lint
@pytest.mark.rule_gate_integrity
@pytest.mark.parametrize(
    "rule_id",
    (
        "component.transformer_winding_map_mismatch",
        "component.mapped_transformer_winding_groups_share_net",
    ),
)
def test_transformer_map_rule_scope_checks_policy_and_scanner_wiring(rule_id: str) -> None:
    paths = set(typecheck_paths_for_rule(rule_id))

    assert {
        "kicad_tooling/ci_hosted_transformer_windings.py",
        "kicad_tooling/hwrepo/component_transformer_winding_map_models.py",
        "kicad_tooling/hwrepo/design_lint_candidate_aggregation.py",
        "kicad_tooling/hwrepo/design_lint_candidate_inputs.py",
        "kicad_tooling/hwrepo/design_lint_candidate_legacy_arguments.py",
        "kicad_tooling/hwrepo/design_lint_component_candidates.py",
        "kicad_tooling/hwrepo/design_lint_evaluation_preparation.py",
        "kicad_tooling/hwrepo/design_lint_missing_evidence.py",
        "kicad_tooling/hwrepo/design_lint_policy_models.py",
        "kicad_tooling/hwrepo/design_lint_rule_types.py",
    } <= paths


@pytest.mark.design_lint
@pytest.mark.connector_lint
@pytest.mark.rule_gate_integrity
def test_unanchored_connector_metadata_scope_checks_native_fixture_wiring() -> None:
    paths = set(
        typecheck_paths_for_rule(
            "connector.footprint_peer_pin_metadata_open_part_id_without_anchor"
        )
    )

    assert {
        "kicad_tooling/ci_hosted_connector_peer_metadata_open_without_anchor_fixture_sources.py",
        "kicad_tooling/ci_hosted_connector_peer_fixture_sources.py",
        "kicad_tooling/ci_hosted_connector_return_context.py",
    } <= paths


@pytest.mark.design_lint
@pytest.mark.connector_lint
@pytest.mark.rule_gate_integrity
def test_connector_pin_inventory_scope_checks_native_fixture_wiring() -> None:
    paths = set(typecheck_paths_for_rule("connector.footprint_peer_pin_inventory_variance_part_id"))

    assert {
        "kicad_tooling/ci_hosted_connector_peer_pin_inventory_variance_fixture_sources.py",
        "kicad_tooling/ci_hosted_connector_peer_fixture_sources.py",
        "kicad_tooling/ci_hosted_connector_return_context.py",
    } <= paths


@pytest.mark.design_lint
@pytest.mark.connector_lint
@pytest.mark.power_lint
@pytest.mark.rule_gate_integrity
@pytest.mark.parametrize(
    "rule_id",
    (
        "connector.generic_peer_power_input_open_outlier",
        "connector.generic_peer_power_output_open_outlier",
    ),
)
def test_generic_power_peer_open_outlier_scope_checks_native_fixture_wiring(rule_id: str) -> None:
    paths = set(typecheck_paths_for_rule(rule_id))

    assert {
        "kicad_tooling/ci_hosted_connector_generic_power_input_open_outlier_fixture_sources.py",
        "kicad_tooling/ci_hosted_connector_generic_power_output_open_outlier_fixture_sources.py",
        "kicad_tooling/ci_hosted_connector_peer_fixture_sources.py",
        "kicad_tooling/ci_hosted_connector_return_context.py",
        "kicad_tooling/hwrepo/design_lint_rule_types.py",
    } <= paths


@pytest.mark.design_lint
@pytest.mark.connector_lint
@pytest.mark.power_lint
@pytest.mark.rule_gate_integrity
def test_unanchored_generic_power_input_outlier_scope_checks_rule_owners() -> None:
    paths = set(
        typecheck_paths_for_rule("connector.generic_peer_power_input_open_outlier_unanchored")
    )

    assert {
        "kicad_tooling/hwrepo/connector_peer_generic_power_input_open_outlier_unanchored.py",
        "kicad_tooling/hwrepo/connector_peer_power_open_outlier_support.py",
        "kicad_tooling/hwrepo/connector_peer_pin_scan.py",
        "kicad_tooling/hwrepo/design_lint_connector_pin_candidates.py",
    } <= paths


@pytest.mark.design_lint
@pytest.mark.connector_lint
@pytest.mark.power_lint
@pytest.mark.rule_gate_integrity
def test_unanchored_generic_power_output_outlier_scope_checks_rule_owners_and_fixtures() -> None:
    paths = set(
        typecheck_paths_for_rule("connector.generic_peer_power_output_open_outlier_unanchored")
    )

    assert {
        "kicad_tooling/hwrepo/connector_peer_generic_power_output_open_outlier_unanchored.py",
        "kicad_tooling/hwrepo/connector_peer_power_open_outlier_support.py",
        "kicad_tooling/hwrepo/connector_peer_pin_scan.py",
        "kicad_tooling/hwrepo/design_lint_connector_pin_candidates.py",
        "kicad_tooling/ci_hosted_connector_generic_power_input_open_outlier_unanchored_fixture_sources.py",
        "kicad_tooling/ci_hosted_connector_generic_power_output_open_outlier_unanchored_fixture_sources.py",
        "kicad_tooling/ci_hosted_connector_generic_power_peer_unanchored_open_outlier_fixture_sources.py",
    } <= paths


@pytest.mark.design_lint
@pytest.mark.connector_lint
@pytest.mark.power_lint
@pytest.mark.rule_gate_integrity
@pytest.mark.parametrize(
    "rule_id",
    (
        "connector.generic_peer_power_input_all_open",
        "connector.generic_peer_power_input_all_open_unanchored",
        "connector.generic_peer_power_output_all_open",
        "connector.generic_peer_power_output_all_open_unanchored",
    ),
)
def test_generic_power_peer_all_open_scope_checks_native_fixture_wiring(rule_id: str) -> None:
    paths = set(typecheck_paths_for_rule(rule_id))

    assert {
        "kicad_tooling/ci_hosted_connector_generic_power_input_all_open_fixture_sources.py",
        "kicad_tooling/ci_hosted_connector_generic_power_input_all_open_unanchored_fixture_sources.py",
        "kicad_tooling/ci_hosted_connector_generic_power_output_all_open_fixture_sources.py",
        "kicad_tooling/ci_hosted_connector_generic_power_output_all_open_unanchored_fixture_sources.py",
        "kicad_tooling/ci_hosted_connector_peer_fixture_sources.py",
        "kicad_tooling/ci_hosted_connector_return_context.py",
        "kicad_tooling/hwrepo/design_lint_rule_types.py",
    } <= paths


@pytest.mark.parametrize(
    ("area", "theme"),
    (
        ("component_lint", "components"),
        ("connector_lint", "connectors"),
        ("interface_lint", "interfaces"),
        ("power_lint", "power"),
        ("return_path_lint", "returns"),
        ("schematic_lint", "schematic"),
        ("schematic_text_lint", "schematic"),
        ("schematic_connectivity_lint", "schematic"),
        ("schematic_hierarchy_lint", "schematic"),
        ("pcb_lint", "pcb"),
        ("pcb_reference_lint", "pcb"),
    ),
)
def test_theme_scope_contains_every_active_owner_in_its_theme(area: str, theme: str) -> None:
    rules = rule_catalog(theme=theme, status="active").rules
    implementations = implementation_paths_by_rule()
    expected = set(RULE_GATE_TYPECHECK_PATHS)
    for rule in rules:
        expected.update(implementations[str(rule.rule_id)])

    assert typecheck_paths_for_area(area) == tuple(sorted(expected))


def test_cross_cutting_and_full_acceptance_areas_keep_package_wide_typechecks() -> None:
    assert typecheck_paths_for_area("architecture") == ()
    assert typecheck_paths_for_area("evidence_lint") == ()
    assert typecheck_paths_for_area("parity_lint") == ()
    assert typecheck_paths_for_area("release_lint") == ()
    assert pyright_command(sys.executable) == (
        sys.executable,
        "-I",
        "-m",
        "pyright",
        "--pythonpath",
        sys.executable,
    )


def test_every_supported_lint_area_has_an_explicit_typecheck_scope() -> None:
    package_wide_areas = {"architecture", "evidence_lint", "parity_lint", "release_lint"}
    actual_package_wide_areas = {area for area in LINT_AREAS if not typecheck_paths_for_area(area)}

    assert actual_package_wide_areas == package_wide_areas
    for area in LINT_AREAS - package_wide_areas:
        paths = typecheck_paths_for_area(area)
        assert paths
        assert validate_typecheck_paths(paths, Path(__file__).parents[1]) == paths

    with pytest.raises(ValueError, match="has no declared Pyright scope"):
        typecheck_paths_for_area("unregistered_lint_area")


def test_ci_lint_area_selects_and_publishes_gate_typechecks(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    scope = parse_tag_message("CI scope\n\nLint-Area: ci_lint\n", frozenset())
    assert scope.pytest_markexpr == "ci_lint"
    assert scope.typecheck_paths == RULE_GATE_TYPECHECK_PATHS

    output = tmp_path / "github-output"
    monkeypatch.setenv("GITHUB_OUTPUT", str(output))
    monkeypatch.delenv("GITHUB_ENV", raising=False)
    write_github_scope(scope)

    assert output.read_text(encoding="utf-8").splitlines() == [
        "markexpr=ci_lint",
        f"typecheckpaths={','.join(RULE_GATE_TYPECHECK_PATHS)}",
    ]


@pytest.mark.parametrize(
    "value",
    (
        "../outside.py",
        "tests/test_probe.py",
        "/kicad_tooling/probe.py",
        "kicad_tooling\\probe.py",
        "kicad_tooling/missing.py",
    ),
)
def test_typecheck_paths_reject_nonportable_or_missing_targets(tmp_path: Path, value: str) -> None:
    with pytest.raises(ValueError, match="typecheck path"):
        validate_typecheck_paths((value,), tmp_path)


def test_typecheck_paths_are_sorted_and_unique(tmp_path: Path) -> None:
    for relative in ("scripts/ci.py", "kicad_tooling/probe.py"):
        target = tmp_path / relative
        target.parent.mkdir(parents=True, exist_ok=True)
        target.write_text("VALUE = 1\n", encoding="utf-8")

    assert validate_typecheck_paths(("scripts/ci.py", "kicad_tooling/probe.py"), tmp_path) == (
        "kicad_tooling/probe.py",
        "scripts/ci.py",
    )
    with pytest.raises(ValueError, match="must be unique"):
        validate_typecheck_paths(("scripts/ci.py", "scripts/ci.py"), tmp_path)


def test_ci_driver_passes_scoped_targets_to_linux_and_windows_pyright(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    target = "kicad_tooling/typecheck_probe.py"
    target_path = tmp_path / target
    target_path.parent.mkdir(parents=True)
    target_path.write_text("VALUE = 1\n", encoding="utf-8")
    monkeypatch.setattr(ci, "ROOT", tmp_path)
    monkeypatch.setattr(
        ci.sys,
        "argv",
        ["scripts/ci.py", "--typecheck-paths", target],
    )
    stage = Mock()
    stage.return_value.stdout = str(tmp_path / "kicad_tooling/__init__.py")
    monkeypatch.setattr(ci, "stage", stage)
    monkeypatch.setattr(ci, "build_distributions", Mock(side_effect=StopIteration))

    with pytest.raises(StopIteration):
        ci.main()

    commands = {call.args[0]: call.args[1] for call in stage.call_args_list}
    assert commands["pyright"] == pyright_command(sys.executable, target_paths=(target,))
    assert commands["windows-types"] == pyright_command(
        sys.executable, target_paths=(target,), windows=True
    )


def test_ci_driver_keeps_unscoped_acceptance_package_wide(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.setattr(ci, "ROOT", tmp_path)
    monkeypatch.setattr(ci.sys, "argv", ["scripts/ci.py"])
    stage = Mock()
    stage.return_value.stdout = str(tmp_path / "kicad_tooling/__init__.py")
    monkeypatch.setattr(ci, "stage", stage)
    monkeypatch.setattr(ci, "build_distributions", Mock(side_effect=StopIteration))

    with pytest.raises(StopIteration):
        ci.main()

    commands = {call.args[0]: call.args[1] for call in stage.call_args_list}
    assert commands["pyright"] == pyright_command(sys.executable)
    assert commands["windows-types"] == pyright_command(sys.executable, windows=True)


def test_ci_tag_requires_each_test_path_to_match_its_area_marker(tmp_path: Path) -> None:
    repository = tmp_path / "repository"
    workflow = repository / ".github/workflows/tooling.yml"
    workflow.parent.mkdir(parents=True)
    workflow.write_text("name: synthetic\n", encoding="utf-8")
    test_module = repository / "tests/test_probe.py"
    test_module.parent.mkdir(parents=True)
    message = "Lint-Area: ci_lint\nTest-Path: tests/test_probe.py\n"

    test_module.write_text(
        "import pytest\npytestmark = pytest.mark.ci_lint\ndef test_probe():\n    pass\n",
        encoding="utf-8",
    )
    scope = read_message_scope(message, repository)
    assert scope.test_paths == ("tests/test_probe.py",)

    test_module.write_text("def test_probe():\n    pass\n", encoding="utf-8")
    with pytest.raises(ValueError, match="no collected test guarded by all area markers"):
        read_message_scope(message, repository)
