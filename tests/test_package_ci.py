"""Focused tests for package acceptance and prerelease lint selection."""

from __future__ import annotations

import re
import subprocess
import tomllib
import zipfile
from pathlib import Path
from unittest.mock import Mock

import pytest

from kicad_tooling.package_assets import REQUIRED_WHEEL_ASSETS, wheel_contents
from kicad_tooling.package_build import clear_distribution_build_cache
from scripts import ci
from scripts.lint_gate_scope import (
    LINT_AREAS,
    active_design_lint_rule_ids,
    configured_native_fixtures,
    parse_tag_message,
    read_tag_scope,
    required_native_fixtures_by_rule,
    write_github_scope,
)


@pytest.mark.parametrize(
    "missing_asset",
    (
        "kicad_tooling/hwrepo/design-lint-rules.json",
        "kicad_tooling/hwrepo/pcb_variant_probe.py.in",
        "kicad_tooling/hwrepo/native_pcb_probe_touch_clearance.py.in",
        "kicad_tooling/hwrepo/assets/three_d_viewer.js",
        "kicad_tooling/hwrepo/assets/threejs-LICENSE.txt",
        "kicad_tooling/package_build.py",
        "kicad_tooling/pytest_scope.py",
        "kicad_tooling/hwrepo/component_bjt_base_drive.py",
        "kicad_tooling/hwrepo/component_bjt_base_bias.py",
        "kicad_tooling/hwrepo/component_bjt_symbols.py",
        "kicad_tooling/hwrepo/component_mosfet_symbols.py",
        "kicad_tooling/hwrepo/design_lint_component_mosfet_terminals.py",
        "kicad_tooling/hwrepo/design_lint_gpio_control_voltage_candidate_evidence.py",
        "kicad_tooling/hwrepo/design_lint_connector_return_signal_net_candidate_evidence.py",
        "kicad_tooling/hwrepo/connector_return_signal_roles.py",
        "kicad_tooling/hwrepo/design_lint_connector_footprint_candidate_evidence.py",
        "kicad_tooling/hwrepo/design_lint_return_candidate_evidence.py",
        "kicad_tooling/hwrepo/component_pin_types.py",
        "kicad_tooling/hwrepo/component_role_models.py",
        "kicad_tooling/hwrepo/power_path_models.py",
        "kicad_tooling/hwrepo/power_sequence_models.py",
        "kicad_tooling/hwrepo/power_connectivity_models.py",
        "kicad_tooling/hwrepo/ic_decoupling_models.py",
        "kicad_tooling/hwrepo/analysis_state_models.py",
        "kicad_tooling/hwrepo/crystal_network_models.py",
        "kicad_tooling/hwrepo/pcb_keepout_models.py",
        "kicad_tooling/hwrepo/usb_c_models.py",
        "kicad_tooling/hwrepo/spi_clock_data_same_net.py",
        "kicad_tooling/hwrepo/spi_control_same_net.py",
        "kicad_tooling/hwrepo/spi_role_assignments.py",
        "kicad_tooling/ci_hosted_spi_clock_control_same_net.py",
        "kicad_tooling/hwrepo/can_tx_rx_same_net.py",
        "kicad_tooling/ci_hosted_can_tx_rx_same_net.py",
        "kicad_tooling/hwrepo/usb_data_same_net.py",
        "kicad_tooling/ci_hosted_usb_data_same_net.py",
        "kicad_tooling/hwrepo/usb_c_cc_same_net.py",
        "kicad_tooling/hwrepo/usb_c_cc_controller_same_net.py",
        "kicad_tooling/hwrepo/usb_c_cc_endpoint_pairing.py",
        "kicad_tooling/hwrepo/design_lint_usb_c_cc_endpoint_candidate_evidence.py",
        "kicad_tooling/hwrepo/design_lint_usb_c_superspeed_lane_candidate_evidence.py",
        "kicad_tooling/hwrepo/serial_endpoint_role_collision.py",
        "kicad_tooling/hwrepo/design_lint_serial_peer_candidate_evidence.py",
        "kicad_tooling/hwrepo/design_lint_usb_peer_candidate_evidence.py",
        "kicad_tooling/hwrepo/mcp_workflow_design_lint.py",
        "kicad_tooling/hwrepo/design_lint_usb_c_same_net_candidates.py",
        "kicad_tooling/ci_hosted_usb_c_cc_controller_same_net.py",
        "kicad_tooling/ci_hosted_usb_c_cc_endpoint_crossed.py",
        "kicad_tooling/ci_hosted_usb_c_cc_same_net.py",
        "kicad_tooling/hwrepo/netlist_pin_assignments.py",
        "kicad_tooling/hwrepo/rs485_ab_same_net.py",
        "kicad_tooling/ci_hosted_rs485_ab_same_net.py",
        "kicad_tooling/ci_hosted_kicad10_images.py",
        "kicad_tooling/hwrepo/can_signal_functions.py",
        "kicad_tooling/hwrepo/can_tx_output_sharing.py",
        "kicad_tooling/hwrepo/component_references.py",
        "kicad_tooling/hwrepo/signal_pair_tx_output_sharing.py",
        "kicad_tooling/ci_hosted_can_tx_output_sharing.py",
        "kicad_tooling/hwrepo/connector_return_distribution_models.py",
        "kicad_tooling/hwrepo/connector_mapped_signal_sharing.py",
        "kicad_tooling/hwrepo/connector_mapped_supply_comparison.py",
        "kicad_tooling/hwrepo/connector_mapped_cross_supply_domains.py",
        "kicad_tooling/hwrepo/design_lint_connector_mapped_cross_supply_evidence.py",
        "kicad_tooling/hwrepo/connector_mapped_cross_return_domains.py",
        "kicad_tooling/hwrepo/design_lint_connector_mapped_cross_return_evidence.py",
        "kicad_tooling/hwrepo/connector_mapped_return_split_nets.py",
        "kicad_tooling/hwrepo/connector_mapped_role_contacts.py",
        "kicad_tooling/hwrepo/design_lint_connector_mapped_role_split_evidence.py",
        "kicad_tooling/hwrepo/connector_mapped_supply_split_nets.py",
        "kicad_tooling/hwrepo/design_lint_connector_mapped_supply_split_evidence.py",
        "kicad_tooling/hwrepo/connector_mapped_signal_split_nets.py",
        "kicad_tooling/hwrepo/pcb_silkscreen_text_thickness_minimum_models.py",
        "kicad_tooling/hwrepo/pcb_silkscreen_text_thickness_minimum_review.py",
        "kicad_tooling/hwrepo/pcb_hole_to_hole_clearance_minimum_models.py",
        "kicad_tooling/hwrepo/pcb_hole_to_hole_clearance_minimum_review.py",
        "kicad_tooling/hwrepo/pcb_silkscreen_clearance_minimum_models.py",
        "kicad_tooling/hwrepo/pcb_silkscreen_clearance_minimum_review.py",
        "kicad_tooling/hwrepo/design_lint_pcb_silkscreen_clearance_evidence.py",
        "kicad_tooling/hwrepo/fixtures/pcb-return-four-port-db9-return-control.kicad_pcb",
        "kicad_tooling/hwrepo/fixtures/pcb-return-four-port-db9-connector-island.kicad_pcb",
        "kicad_tooling/hwrepo/fixtures/pcb-return-four-port-db9-single-open.kicad_pcb",
    ),
    ids=(
        "rule-catalog",
        "native-pcb-variant-probe",
        "native-touch-clearance-probe",
        "offline-3d-viewer-bundle",
        "offline-3d-viewer-license",
        "package-build-service",
        "pytest-scope-service",
        "bjt-base-drive-rule",
        "bjt-base-bias-rule",
        "bjt-symbol-role-owner",
        "mosfet-symbol-role-owner",
        "mosfet-same-net-lint-owner",
        "gpio-control-voltage-candidate-evidence",
        "connector-return-signal-evidence-owner",
        "connector-return-signal-role-parser",
        "connector-footprint-peer-evidence-owner",
        "return-candidate-evidence-owner",
        "component-pin-type-service",
        "component-role-models",
        "power-path-models",
        "power-sequence-models",
        "power-connectivity-models",
        "ic-decoupling-models",
        "analysis-state-models",
        "crystal-network-models",
        "pcb-keepout-models",
        "usb-c-models",
        "spi-clock-control-same-net-lint-owner",
        "spi-clock-chip-select-same-net-lint-owner",
        "spi-role-assignments-service",
        "spi-clock-control-same-net-native-fixture-lane",
        "can-tx-rx-same-net-rule-owner",
        "can-tx-rx-same-net-native-fixture-lane",
        "usb-data-same-net-rule-owner",
        "usb-data-same-net-native-fixture-lane",
        "usb-c-cc-same-net-rule-owner",
        "usb-c-cc-controller-same-net-rule-owner",
        "usb-c-cc-endpoint-crossed-rule-owner",
        "usb-c-cc-endpoint-crossed-evidence-owner",
        "usb-c-superspeed-lane-evidence-owner",
        "serial-endpoint-role-collision-rule-owner",
        "serial-peer-candidate-evidence-owner",
        "usb-peer-candidate-evidence-owner",
        "mcp-workflow-design-lint-catalog",
        "usb-c-same-net-candidate-coordinator",
        "usb-c-cc-controller-native-fixture-lane",
        "usb-c-cc-endpoint-crossed-native-fixture-lane",
        "usb-c-cc-same-net-native-fixture-lane",
        "shared-pin-net-assignment-projection",
        "rs485-ab-same-net-rule-owner",
        "rs485-ab-same-net-native-fixture-lane",
        "shared-kicad10-native-images",
        "can-signal-functions",
        "can-tx-output-sharing-rule-owner",
        "component-reference-service",
        "shared-tx-output-groups",
        "can-tx-output-sharing-native-fixture-lane",
        "connector-return-distribution-models",
        "mapped-connector-signal-sharing-rule-owner",
        "mapped-supply-comparison",
        "mapped-cross-supply-rule-owner",
        "mapped-cross-supply-evidence-owner",
        "mapped-cross-return-rule-owner",
        "mapped-cross-return-evidence-owner",
        "mapped-connector-return-split-nets-rule-owner",
        "mapped-connector-role-contacts",
        "mapped-connector-role-split-evidence",
        "mapped-connector-supply-split-nets-rule-owner",
        "mapped-connector-supply-split-evidence-owner",
        "mapped-connector-signal-split-nets-rule-owner",
        "silkscreen-text-thickness-minimum-models",
        "silkscreen-text-thickness-minimum-rule-owner",
        "hole-to-hole-clearance-minimum-models",
        "hole-to-hole-clearance-minimum-rule-owner",
        "silkscreen-clearance-minimum-models",
        "silkscreen-clearance-minimum-rule-owner",
        "silkscreen-clearance-minimum-evidence-owner",
        "four-port-return-control-board",
        "four-port-return-island-board",
        "four-port-return-open-contact-board",
    ),
)
@pytest.mark.architecture
def test_wheel_requires_rule_catalog_and_theme_owned_models(
    tmp_path: Path, missing_asset: str
) -> None:
    wheel = tmp_path / "synthetic.whl"
    with zipfile.ZipFile(wheel, "w") as archive:
        archive.writestr(
            "synthetic.dist-info/METADATA",
            "Name: kicad-team-tooling\nVersion: 1.0.0\n\n",
        )
        for path in REQUIRED_WHEEL_ASSETS - {missing_asset}:
            archive.writestr(path, "synthetic")
    with pytest.raises(ValueError, match=re.escape(missing_asset)):
        wheel_contents(wheel)


def test_lint_tag_declares_one_area_and_only_configured_native_fixtures() -> None:
    repository = Path(__file__).resolve().parents[1]
    fixtures = configured_native_fixtures(repository)
    scope = parse_tag_message(
        "CAN peer reference review lint gate\n\n"
        "Lint-Area: interface_lint\n"
        "Native-Fixture: KICAD_RUN_NATIVE_CAN_PEER_REFERENCE_FIXTURES\n",
        fixtures,
    )
    assert scope.pytest_markexpr == "design_lint and interface_lint"
    assert scope.native_fixtures == ("KICAD_RUN_NATIVE_CAN_PEER_REFERENCE_FIXTURES",)


def test_lint_tag_selects_bjt_base_drive_and_its_native_fixture_switch() -> None:
    repository = Path(__file__).resolve().parents[1]
    fixtures = configured_native_fixtures(repository)
    scope = parse_tag_message(
        "BJT base-drive rule gate\n\n"
        "Lint-Rule: component.bjt_base_direct_drive\n"
        "Native-Fixture: KICAD_RUN_NATIVE_COMPONENT_BASE_DRIVE_FIXTURES\n",
        fixtures,
        active_design_lint_rule_ids(),
        required_native_fixtures_by_rule(),
    )

    assert scope.rule_id == "component.bjt_base_direct_drive"
    assert scope.native_fixtures == ("KICAD_RUN_NATIVE_COMPONENT_BASE_DRIVE_FIXTURES",)
    assert scope.pytest_markexpr == (
        'design_lint and (design_lint_rule(rule_id="component.bjt_base_direct_drive") '
        "or rule_gate_integrity)"
    )


def test_lint_tag_areas_are_registered_pytest_markers() -> None:
    repository = Path(__file__).resolve().parents[1]
    configuration = tomllib.loads((repository / "pyproject.toml").read_text(encoding="utf-8"))
    markers = {
        marker.split(":", 1)[0]
        for marker in configuration["tool"]["pytest"]["ini_options"]["markers"]
    }
    assert LINT_AREAS <= markers


@pytest.mark.architecture
def test_architecture_lint_tag_selects_only_architecture_tests() -> None:
    scope = parse_tag_message("Architecture guardrail\n\nLint-Area: architecture\n", frozenset())
    assert scope.pytest_markexpr == "architecture"


def test_design_lint_parent_tag_does_not_repeat_its_marker() -> None:
    scope = parse_tag_message("Complete design-lint slice\n\nLint-Area: design_lint\n", frozenset())
    assert scope.pytest_markexpr == "design_lint"


@pytest.mark.design_lint
@pytest.mark.catalog_lint
def test_catalog_lint_tag_selects_only_catalog_regressions() -> None:
    scope = parse_tag_message("Catalog consistency gate\n\nLint-Area: catalog_lint\n", frozenset())
    assert scope.pytest_markexpr == "design_lint and catalog_lint"


@pytest.mark.ci_lint
def test_annotated_area_and_rule_tags_resolve_scope_and_write_github_action_files(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    repository = tmp_path / "repository"
    workflow = repository / ".github/workflows/tooling.yml"
    workflow.parent.mkdir(parents=True)
    workflow.write_text(
        "          KICAD_RUN_NATIVE_CAN_PEER_REFERENCE_FIXTURES: '1'\n"
        "          KICAD_RUN_NATIVE_POWER_SEQUENCE_FIXTURES: '1'\n"
        "          KICAD_RUN_NATIVE_SERIAL_PEER_FIXTURES: '1'\n"
        "          KICAD_RUN_NATIVE_DIGITAL_PEER_FIXTURES: '1'\n",
        encoding="utf-8",
    )
    (repository / "source.txt").write_text("synthetic\n", encoding="utf-8")
    commands = (
        ("init", "-q"),
        ("config", "user.email", "lint-test@example.invalid"),
        ("config", "user.name", "Lint Test"),
        ("add", "--all"),
        ("commit", "-m", "Synthetic lint gate"),
        (
            "tag",
            "-a",
            "v0.5.0rc1",
            "-m",
            "Synthetic interface lint gate",
            "-m",
            "Lint-Area: interface_lint",
            "-m",
            "Native-Fixture: KICAD_RUN_NATIVE_CAN_PEER_REFERENCE_FIXTURES",
        ),
    )
    for command in commands:
        subprocess.run(("git", *command), cwd=repository, check=True, capture_output=True)

    scope = read_tag_scope("v0.5.0rc1", repository)
    output = tmp_path / "github-output"
    environment = tmp_path / "github-environment"
    monkeypatch.setenv("GITHUB_OUTPUT", str(output))
    monkeypatch.setenv("GITHUB_ENV", str(environment))
    write_github_scope(scope)

    assert output.read_text(encoding="utf-8").splitlines() == [
        "markexpr=design_lint and interface_lint",
        f"typecheckpaths={','.join(scope.typecheck_paths)}",
    ]
    assert environment.read_text(encoding="utf-8") == (
        "KICAD_RUN_NATIVE_CAN_PEER_REFERENCE_FIXTURES=1\n"
    )

    rule_id = "power.mapped_sequence_dependency_mismatch"
    subprocess.run(
        (
            "git",
            "tag",
            "-a",
            "v0.5.0rc2",
            "-m",
            "Synthetic power lint gate",
            "-m",
            f"Lint-Rule: {rule_id}",
            "-m",
            "Native-Fixture: KICAD_RUN_NATIVE_POWER_SEQUENCE_FIXTURES",
        ),
        cwd=repository,
        check=True,
        capture_output=True,
    )
    rule_scope = read_tag_scope("v0.5.0rc2", repository)
    expected_rule_markexpr = (
        f'design_lint and (design_lint_rule(rule_id="{rule_id}") or rule_gate_integrity)'
    )
    assert rule_scope.pytest_markexpr == expected_rule_markexpr
    assert rule_scope.native_fixtures == ("KICAD_RUN_NATIVE_POWER_SEQUENCE_FIXTURES",)
    output.write_text("", encoding="utf-8")
    environment.write_text("", encoding="utf-8")
    write_github_scope(rule_scope)
    assert output.read_text(encoding="utf-8").splitlines() == [
        f"markexpr={expected_rule_markexpr}",
        f"typecheckpaths={','.join(rule_scope.typecheck_paths)}",
    ]
    assert environment.read_text(encoding="utf-8") == (
        "KICAD_RUN_NATIVE_POWER_SEQUENCE_FIXTURES=1\n"
    )

    serial_rule_id = "bus.serial_peer_reference_review"
    subprocess.run(
        (
            "git",
            "tag",
            "-a",
            "v0.5.0rc3",
            "-m",
            "Serial reference lint with neighboring native lane",
            "-m",
            f"Lint-Rule: {serial_rule_id}",
            "-m",
            "Native-Fixture: KICAD_RUN_NATIVE_SERIAL_PEER_FIXTURES",
        ),
        cwd=repository,
        check=True,
        capture_output=True,
    )
    with pytest.raises(ValueError, match="requires Native-Fixture declarations"):
        read_tag_scope("v0.5.0rc3", repository)

    subprocess.run(
        (
            "git",
            "tag",
            "-a",
            "v0.5.0rc4",
            "-m",
            "Serial reference lint with required exact native lane",
            "-m",
            f"Lint-Rule: {serial_rule_id}",
            "-m",
            "Native-Fixture: KICAD_RUN_NATIVE_DIGITAL_PEER_FIXTURES",
        ),
        cwd=repository,
        check=True,
        capture_output=True,
    )
    serial_scope = read_tag_scope("v0.5.0rc4", repository)
    assert serial_scope.pytest_markexpr == (
        f'design_lint and (design_lint_rule(rule_id="{serial_rule_id}") or rule_gate_integrity)'
    )
    assert serial_scope.native_fixtures == ("KICAD_RUN_NATIVE_DIGITAL_PEER_FIXTURES",)


@pytest.mark.parametrize(
    ("message", "fixtures", "rule_ids", "error"),
    (
        ("Missing selector", frozenset(), frozenset(), "exactly one Lint-Area or Lint-Rule"),
        (
            "Lint-Area: unknown_theme",
            frozenset(),
            frozenset(),
            "unsupported Lint-Area",
        ),
        (
            "Lint-Rule: power.unknown_rule",
            frozenset(),
            frozenset(),
            "unknown or inactive Lint-Rule",
        ),
        (
            "Lint-Area: power_lint\nLint-Rule: power.mapped_sequence_dependency_mismatch",
            frozenset(),
            frozenset({"power.mapped_sequence_dependency_mismatch"}),
            "exactly one Lint-Area or Lint-Rule",
        ),
        (
            "Lint-Area: interface_lint\nNative-Fixture: KICAD_RUN_NATIVE_NOT_REAL",
            frozenset(),
            frozenset(),
            "absent from full acceptance",
        ),
        (
            (
                "Lint-Area: interface_lint\n"
                "Native-Fixture: KICAD_RUN_NATIVE_CAN_PEER_FIXTURES\n"
                "Native-Fixture: KICAD_RUN_NATIVE_CAN_PEER_FIXTURES"
            ),
            frozenset({"KICAD_RUN_NATIVE_CAN_PEER_FIXTURES"}),
            frozenset(),
            "more than once",
        ),
    ),
)
def test_lint_tag_rejects_ambiguous_or_unconfigured_scope(
    message: str, fixtures: frozenset[str], rule_ids: frozenset[str], error: str
) -> None:
    with pytest.raises(ValueError, match=error):
        parse_tag_message(message, fixtures, rule_ids)


def test_distribution_build_clears_stale_staging_without_removing_receipts(
    tmp_path: Path,
) -> None:
    stale_module = tmp_path / "build/lib/kicad_tooling/hwrepo/removed_rule.py"
    stale_bdist = tmp_path / "build/bdist.synthetic"
    stale_temp = tmp_path / "build/temp.synthetic"
    receipt = tmp_path / "build/ci/run-1/events.jsonl"
    native_receipt = tmp_path / "build/native/run-1/snapshot.json"
    for path in (
        stale_module,
        stale_bdist / "payload",
        stale_temp / "payload",
        receipt,
        native_receipt,
    ):
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text("generated", encoding="utf-8")

    clear_distribution_build_cache(tmp_path)

    assert not (tmp_path / "build/lib").exists()
    assert not stale_bdist.exists()
    assert not stale_temp.exists()
    assert receipt.read_text(encoding="utf-8") == "generated"
    assert native_receipt.read_text(encoding="utf-8") == "generated"


def test_stale_install_is_rejected_before_regressions(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.setattr(ci, "ROOT", tmp_path)
    monkeypatch.setattr(ci.sys, "argv", ["scripts/ci.py"])
    stage = Mock()
    stage.return_value.stdout = str(tmp_path / "other/kicad_tooling/__init__.py")
    monkeypatch.setattr(ci, "stage", stage)

    assert ci.main() == 1
    assert [call.args[0] for call in stage.call_args_list] == ["development-install"]


def test_native_schematic_geometry_gate_remains_opt_in_at_package_level(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.setattr(ci, "ROOT", tmp_path)
    monkeypatch.setattr(ci.sys, "argv", ["scripts/ci.py"])
    monkeypatch.setenv("KICAD_RUN_NATIVE_SCHEMATIC_GEOMETRY", "1")
    stage = Mock()
    stage.return_value.stdout = str(tmp_path / "kicad_tooling/__init__.py")
    monkeypatch.setattr(ci, "stage", stage)
    native_geometry = Mock()
    monkeypatch.setattr("kicad_tooling.hwrepo.native_geometry_lane.run", native_geometry)
    monkeypatch.setattr(
        ci,
        "build_distributions",
        Mock(side_effect=StopIteration("stop after checks")),
    )

    with pytest.raises(StopIteration, match="stop after checks"):
        ci.main()

    native_geometry.assert_called_once()
    assert native_geometry.call_args.args[0] == tmp_path
    assert native_geometry.call_args.args[1].parent == tmp_path / "build/ci"
    assert native_geometry.call_args.args[2] is stage
