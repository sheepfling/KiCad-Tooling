"""Guard the typed evidence route for power and supply candidate sources."""

from __future__ import annotations

import ast

import pytest

from kicad_tooling.hwrepo.design_lint_catalog import rule_catalog
from tests.lint_architecture_support import HWREPO, IMPLEMENTATION_MAX_LINES, line_count

pytestmark = [
    pytest.mark.architecture,
    pytest.mark.design_lint,
    pytest.mark.power_lint,
    pytest.mark.component_lint,
    pytest.mark.evidence_lint,
]

_SOURCE_LOOPS = {
    "same_voltage_power_inputs_on_different_nets",
    "ic_power_rails_without_fitted_capacitors",
    "power_inputs_without_supported_source_paths",
    "connector_capacitor_only_nets",
    "component_supply_pins_on_different_nets",
    "numbered_power_rail_groups",
}


def test_power_source_projections_have_a_small_typed_owner() -> None:
    owner = HWREPO / "design_lint_power_candidate_evidence.py"
    adapter = HWREPO / "design_lint_power_candidates.py"
    owner_tree = ast.parse(owner.read_text(encoding="utf-8"), filename=owner.name)
    source_types = {
        "SplitPowerInputDomains",
        "PowerRailCapacitorGap",
        "PowerInputSourcePathGap",
        "ConnectorCapacitorOnlyNet",
        "RepeatedComponentSupplyPins",
        "NumberedPowerRailGroup",
        "NamedPowerPinNetRoleConflictEvidence",
        "NamedSupplyPinNegativeRailEvidence",
        "IcDecouplingFindingEvidence",
        "RegulatorPassiveTopologyFindingEvidence",
        "SeriesCapacitorBalanceReview",
    }
    source_type_imports = {
        alias.name: node
        for node in owner_tree.body
        if isinstance(node, ast.ImportFrom)
        for alias in node.names
        if alias.name in source_types
    }

    assert line_count(owner) < IMPLEMENTATION_MAX_LINES
    assert line_count(adapter) < IMPLEMENTATION_MAX_LINES
    assert source_types <= source_type_imports.keys()
    assert all(
        source_type_imports[name].level == 0
        and (source_type_imports[name].module or "").startswith("kicad_tooling.hwrepo.")
        for name in source_types
    )
    assert any(
        isinstance(node, ast.AnnAssign)
        and isinstance(node.target, ast.Name)
        and node.target.id == "PowerCandidateSource"
        and isinstance(node.annotation, ast.Name)
        and node.annotation.id == "TypeAlias"
        for node in owner_tree.body
    )
    assert any(
        isinstance(node, ast.FunctionDef) and node.name == "project_power_candidate_evidence"
        for node in owner_tree.body
    )
    assert any(
        isinstance(node, ast.ClassDef) and node.name == "PowerCandidate" for node in owner_tree.body
    )
    assert any(
        isinstance(node, ast.ImportFrom)
        and node.module == "design_lint_types"
        and "CandidateEvidenceProjection" in {alias.name for alias in node.names}
        for node in owner_tree.body
    )


def test_each_power_source_loop_uses_the_typed_projection_adapter() -> None:
    path = HWREPO / "design_lint_power_candidates.py"
    tree = ast.parse(path.read_text(encoding="utf-8"), filename=path.name)
    evidence_path = HWREPO / "design_lint_power_candidate_evidence.py"
    evidence_tree = ast.parse(evidence_path.read_text(encoding="utf-8"))
    scan = next(
        node
        for node in tree.body
        if isinstance(node, ast.FunctionDef) and node.name == "scan_power_candidates"
    )
    loops = {
        node.iter.func.id: node
        for node in ast.walk(scan)
        if isinstance(node, ast.For)
        and isinstance(node.iter, ast.Call)
        and isinstance(node.iter.func, ast.Name)
    }

    assert _SOURCE_LOOPS <= loops.keys()
    for source_name in _SOURCE_LOOPS:
        loop = loops[source_name]
        if source_name == "same_voltage_power_inputs_on_different_nets":
            assert any(
                isinstance(node, ast.Call)
                and isinstance(node.func, ast.Name)
                and node.func.id == "same_voltage_power_input_candidate"
                for node in ast.walk(loop)
            ), source_name
            candidate_builder = next(
                node
                for node in evidence_tree.body
                if isinstance(node, ast.FunctionDef)
                and node.name == "same_voltage_power_input_candidate"
            )
            constructor_tree = ast.walk(candidate_builder)
        else:
            constructor_tree = ast.walk(loop)
        assert any(
            isinstance(node, ast.Call)
            and isinstance(node.func, ast.Attribute)
            and node.func.attr == "from_source_evidence"
            for node in constructor_tree
        ), source_name
        assert not any(
            isinstance(node, ast.keyword) and node.arg == "evidence" for node in ast.walk(loop)
        ), source_name


def test_power_theme_scan_accepts_one_named_request() -> None:
    path = HWREPO / "design_lint_power_candidates.py"
    tree = ast.parse(path.read_text(encoding="utf-8"), filename=path.name)
    scan = next(
        node
        for node in tree.body
        if isinstance(node, ast.FunctionDef) and node.name == "scan_power_candidates"
    )

    assert len(scan.args.args) == 1
    assert scan.args.args[0].arg == "request"
    assert isinstance(scan.args.args[0].annotation, ast.Name)
    assert scan.args.args[0].annotation.id == "PowerCandidateScanInputs"
    assert not scan.args.kwonlyargs


def test_power_pin_role_rules_use_bounded_source_evidence() -> None:
    source_owner = HWREPO / "design_lint_power_pin_role_evidence.py"
    source_tree = ast.parse(source_owner.read_text(encoding="utf-8"), filename=source_owner.name)
    source_classes = {node.name for node in source_tree.body if isinstance(node, ast.ClassDef)}

    assert line_count(source_owner) < IMPLEMENTATION_MAX_LINES
    assert source_classes >= {
        "NamedPowerPinNetRoleConflictEvidence",
        "NamedSupplyPinNegativeRailEvidence",
    }

    routes = {
        "power_pin_net_roles.py": (
            "named_power_pin_net_role_conflicts",
            "power.pin_function_net_role_conflict",
            "NamedPowerPinNetRoleConflictEvidence",
        ),
        "power_negative_rail.py": (
            "positive_supply_pins_on_negative_rails",
            "power.named_supply_pin_on_negative_rail",
            "NamedSupplyPinNegativeRailEvidence",
        ),
    }
    for filename, (function_name, rule_id, evidence_name) in routes.items():
        path = HWREPO / filename
        tree = ast.parse(path.read_text(encoding="utf-8"), filename=path.name)
        function = next(
            node
            for node in tree.body
            if isinstance(node, ast.FunctionDef) and node.name == function_name
        )
        calls = [node for node in ast.walk(function) if isinstance(node, ast.Call)]
        assert any(
            isinstance(node.func, ast.Attribute) and node.func.attr == "from_source_evidence"
            for node in calls
        ), function_name
        assert not any(
            isinstance(node, ast.keyword) and node.arg == "evidence" for node in ast.walk(function)
        ), function_name

        rule = rule_catalog(rule_id=rule_id).rules[0]
        assert "kicad_tooling/hwrepo/design_lint_power_candidate_evidence.py#PowerCandidate" in (
            rule.implementation_refs
        )
        assert (
            f"kicad_tooling/hwrepo/design_lint_power_pin_role_evidence.py#{evidence_name}"
            in rule.implementation_refs
        )


def test_authored_power_map_rules_use_bounded_source_evidence() -> None:
    routes = {
        "design_lint_power_decoupling.py": (
            "ic_decoupling_candidates",
            "power.ic_decoupling_below_project_minimum",
            "kicad_tooling/hwrepo/design_lint_ic_decoupling_candidate_evidence.py#IcDecouplingFindingEvidence",
        ),
        "design_lint_power_regulator_passives.py": (
            "regulator_required_passive_candidates",
            "power.regulator_required_passive_topology_mismatch",
            "kicad_tooling/hwrepo/design_lint_regulator_passive_candidate_evidence.py#RegulatorPassiveTopologyFindingEvidence",
        ),
    }
    source_owners = (
        "design_lint_ic_decoupling_candidate_evidence.py",
        "design_lint_regulator_passive_candidate_evidence.py",
    )
    for filename in (*source_owners, *routes):
        assert line_count(HWREPO / filename) < IMPLEMENTATION_MAX_LINES

    for filename, (function_name, rule_id, source_reference) in routes.items():
        path = HWREPO / filename
        tree = ast.parse(path.read_text(encoding="utf-8"), filename=path.name)
        function = next(
            node
            for node in tree.body
            if isinstance(node, ast.FunctionDef) and node.name == function_name
        )
        calls = [node for node in ast.walk(function) if isinstance(node, ast.Call)]
        assert any(
            isinstance(node.func, ast.Attribute) and node.func.attr == "from_source_evidence"
            for node in calls
        ), function_name
        assert not any(
            isinstance(node, ast.keyword) and node.arg == "evidence" for node in ast.walk(function)
        ), function_name

        rule = rule_catalog(rule_id=rule_id).rules[0]
        assert source_reference in rule.implementation_refs
        assert "kicad_tooling/hwrepo/design_lint_power_candidate_evidence.py#PowerCandidate" in (
            rule.implementation_refs
        )
        assert (
            "kicad_tooling/hwrepo/design_lint_power_candidate_evidence.py#project_power_candidate_evidence"
            in rule.implementation_refs
        )
        expected_validation_owner = (
            "kicad_tooling/hwrepo/design_lint_ic_decoupling_candidate_evidence.py#review_ic_decoupling_requirement"
            if rule_id == "power.ic_decoupling_below_project_minimum"
            else "kicad_tooling/hwrepo/regulator_passive_checks.py#regulator_passive_topology_issues"
        )
        assert expected_validation_owner in rule.implementation_refs


def test_series_storage_balance_candidate_has_a_small_typed_power_owner() -> None:
    source_owner = HWREPO / "power_series_capacitor_balance.py"
    candidate_owner = HWREPO / "design_lint_power_series_storage.py"
    source_tree = ast.parse(source_owner.read_text(encoding="utf-8"), filename=source_owner.name)
    candidate_tree = ast.parse(
        candidate_owner.read_text(encoding="utf-8"), filename=candidate_owner.name
    )
    candidate_function = next(
        node
        for node in candidate_tree.body
        if isinstance(node, ast.FunctionDef) and node.name == "series_capacitor_balance_candidates"
    )
    candidate_calls = [node for node in ast.walk(candidate_function) if isinstance(node, ast.Call)]
    rule = rule_catalog(rule_id="power.series_capacitor_balance_review").rules[0]

    assert line_count(source_owner) < IMPLEMENTATION_MAX_LINES
    assert line_count(candidate_owner) < IMPLEMENTATION_MAX_LINES
    assert {node.name for node in source_tree.body if isinstance(node, ast.ClassDef)} >= {
        "SeriesCapacitorCell",
        "SeriesCapacitorBalanceReview",
    }
    assert any(
        isinstance(node, ast.FunctionDef) and node.name == "series_capacitor_balance_reviews"
        for node in source_tree.body
    )
    assert any(
        isinstance(node.func, ast.Attribute) and node.func.attr == "from_source_evidence"
        for node in candidate_calls
    )
    assert not any(
        isinstance(node, ast.keyword) and node.arg == "evidence" for node in candidate_calls
    )
    assert rule.theme == "power"
    assert rule.implementation_owner == (
        "kicad_tooling/hwrepo/design_lint_power_series_storage.py#"
        "series_capacitor_balance_candidates"
    )
    assert (
        "kicad_tooling/hwrepo/power_series_capacitor_balance.py#series_capacitor_balance_reviews"
        in rule.implementation_refs
    )


def test_gpio_control_voltage_candidate_uses_a_typed_source_owner() -> None:
    source_owner = HWREPO / "power_gpio_control_voltage_candidate_evidence.py"
    predicate = HWREPO / "power_gpio_control_voltage.py"
    source_tree = ast.parse(source_owner.read_text(encoding="utf-8"), filename=source_owner.name)

    assert line_count(source_owner) < IMPLEMENTATION_MAX_LINES
    assert line_count(predicate) < IMPLEMENTATION_MAX_LINES
    assert {node.name for node in source_tree.body if isinstance(node, ast.ClassDef)} >= {
        "GpioControlVoltageCandidateSource",
        "GpioControlVoltageCandidate",
    }
    assert any(
        isinstance(node, ast.FunctionDef) and node.name == "project_gpio_control_voltage_candidate"
        for node in source_tree.body
    )

    predicate_tree = ast.parse(predicate.read_text(encoding="utf-8"), filename=predicate.name)
    candidate_calls = [
        node
        for node in ast.walk(predicate_tree)
        if isinstance(node, ast.Call)
        and isinstance(node.func, ast.Name)
        and node.func.id == "Candidate"
    ]
    assert not candidate_calls
    rule = rule_catalog(rule_id="power.gpio_to_control_input_voltage_review").rules[0]
    assert (
        "kicad_tooling/hwrepo/power_gpio_control_voltage_candidate_evidence.py#GpioControlVoltageCandidate"
        in rule.implementation_refs
    )


def test_open_drain_control_voltage_candidate_uses_a_typed_source_owner() -> None:
    source_owner = HWREPO / "power_open_drain_control_voltage_candidate_evidence.py"
    predicate = HWREPO / "power_open_drain_control_voltage.py"
    source_tree = ast.parse(source_owner.read_text(encoding="utf-8"), filename=source_owner.name)
    predicate_tree = ast.parse(predicate.read_text(encoding="utf-8"), filename=predicate.name)

    assert line_count(source_owner) < IMPLEMENTATION_MAX_LINES
    assert line_count(predicate) < IMPLEMENTATION_MAX_LINES
    assert {node.name for node in source_tree.body if isinstance(node, ast.ClassDef)} >= {
        "OpenDrainControlVoltageCandidateSource",
        "OpenDrainControlVoltageCandidate",
    }
    assert any(
        isinstance(node, ast.FunctionDef)
        and node.name == "project_open_drain_control_voltage_candidate"
        for node in source_tree.body
    )
    assert not any(
        isinstance(node, ast.Call)
        and isinstance(node.func, ast.Name)
        and node.func.id == "Candidate"
        for node in ast.walk(predicate_tree)
    )

    rule = rule_catalog(rule_id="power.open_drain_control_input_pullup_voltage_review").rules[0]
    assert (
        "kicad_tooling/hwrepo/power_open_drain_control_voltage_candidate_evidence.py#OpenDrainControlVoltageCandidate"
        in rule.implementation_refs
    )
    assert (
        "kicad_tooling/hwrepo/power_open_drain_control_voltage_candidate_evidence.py#OpenDrainControlVoltageCandidateSource"
        in rule.implementation_refs
    )
    assert (
        "kicad_tooling/hwrepo/power_open_drain_control_voltage_candidate_evidence.py#project_open_drain_control_voltage_candidate"
        in rule.implementation_refs
    )


def test_connector_capacitor_only_review_uses_the_canonical_pin_index() -> None:
    owner = HWREPO / "net_dc_reference.py"
    tree = ast.parse(owner.read_text(encoding="utf-8"), filename=owner.name)
    predicate = next(
        node
        for node in tree.body
        if isinstance(node, ast.FunctionDef) and node.name == "connector_capacitor_only_nets"
    )
    imports_index = any(
        isinstance(node, ast.ImportFrom)
        and node.level == 1
        and node.module == "netlist_pin_assignments"
        and {alias.name for alias in node.names} >= {"NetlistPinNetIndex", "netlist_pin_net_index"}
        for node in tree.body
    )
    nets_by_pin = [
        node
        for node in predicate.body
        if isinstance(node, ast.AnnAssign)
        and isinstance(node.target, ast.Name)
        and node.target.id == "nets_by_pin"
    ]

    assert line_count(owner) < IMPLEMENTATION_MAX_LINES
    assert imports_index
    assert len(nets_by_pin) == 1
    assert isinstance(nets_by_pin[0].annotation, ast.Name)
    assert nets_by_pin[0].annotation.id == "NetlistPinNetIndex"
    assert isinstance(nets_by_pin[0].value, ast.Call)
    assert isinstance(nets_by_pin[0].value.func, ast.Name)
    assert nets_by_pin[0].value.func.id == "netlist_pin_net_index"
    assert len(nets_by_pin[0].value.args) == 1
    assert isinstance(nets_by_pin[0].value.args[0], ast.Name)
    assert nets_by_pin[0].value.args[0].id == "observed"


def test_power_source_path_scan_reuses_the_canonical_typed_pin_index() -> None:
    owner = HWREPO / "power_pin_paths.py"
    tree = ast.parse(owner.read_text(encoding="utf-8"), filename=owner.name)
    imports_index = any(
        isinstance(node, ast.ImportFrom)
        and node.level == 1
        and node.module == "netlist_pin_assignments"
        and {alias.name for alias in node.names} >= {"NetlistPinNetIndex", "netlist_pin_net_index"}
        for node in tree.body
    )
    scan = next(
        node
        for node in tree.body
        if isinstance(node, ast.FunctionDef)
        and node.name == "power_inputs_without_supported_source_paths"
    )
    index_calls = [
        node
        for node in ast.walk(scan)
        if isinstance(node, ast.Call)
        and isinstance(node.func, ast.Name)
        and node.func.id == "netlist_pin_net_index"
    ]
    native_net_loops = [
        node
        for node in ast.walk(scan)
        if isinstance(node, ast.For)
        and isinstance(node.iter, ast.Call)
        and isinstance(node.iter.func, ast.Attribute)
        and node.iter.func.attr == "items"
        and isinstance(node.iter.func.value, ast.Attribute)
        and node.iter.func.value.attr == "nets"
        and isinstance(node.iter.func.value.value, ast.Name)
        and node.iter.func.value.value.id == "observed"
    ]

    assert line_count(owner) < IMPLEMENTATION_MAX_LINES
    assert imports_index
    assert len(index_calls) == 1
    assert len(native_net_loops) == 1
    for name in (
        "_native_two_pin_nets",
        "_fitted_capacitors_to_return",
        "_supported_path_edges",
    ):
        function = next(
            node for node in tree.body if isinstance(node, ast.FunctionDef) and node.name == name
        )
        index_parameter = next(
            argument for argument in function.args.args if argument.arg == "nets_by_pin"
        )
        assert isinstance(index_parameter.annotation, ast.Name), name
        assert index_parameter.annotation.id == "NetlistPinNetIndex", name
