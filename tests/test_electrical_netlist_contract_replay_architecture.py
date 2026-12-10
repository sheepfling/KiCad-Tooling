"""Guard the typed netlist replay boundary and electrical report ordering."""

from __future__ import annotations

import ast

import pytest

from kicad_tooling.hwrepo.analysis_state_models import AnalysisNotApplicable
from kicad_tooling.hwrepo.electrical_analysis_contract_models import ElectricalAnalysisContract
from kicad_tooling.hwrepo.grounding_models import GroundDomain, GroundingAnalysis
from kicad_tooling.hwrepo.pcb_return_path_models import (
    PcbReturnDomainRequirement,
    PcbReturnEndpointRequirement,
    PcbReturnPathsAnalysis,
)
from tests.lint_architecture_support import IMPLEMENTATION_MAX_LINES, REPO_ROOT, line_count

pytestmark = [pytest.mark.architecture, pytest.mark.evidence_lint]

OWNER = REPO_ROOT / "kicad_tooling/hwrepo/electrical_netlist_contract_replay.py"
COORDINATOR = REPO_ROOT / "kicad_tooling/hwrepo/electrical_evidence_contract_checks.py"
VERIFIER = REPO_ROOT / "kicad_tooling/hwrepo/electrical_evidence.py"
NATIVE_VERIFIER = REPO_ROOT / "kicad_tooling/hwrepo/native_evidence.py"
RELEASE_VERIFIER = REPO_ROOT / "kicad_tooling/hwrepo/release.py"
RELEASE_PREPARATION = REPO_ROOT / "kicad_tooling/hwrepo/release_preparation.py"
LIVE_RUNNER = REPO_ROOT / "kicad_tooling/hwrepo/electrical_runner.py"


def test_netlist_replay_has_a_focused_typed_owner() -> None:
    owner = ast.parse(OWNER.read_text(), filename=str(OWNER))
    coordinator = ast.parse(COORDINATOR.read_text(), filename=str(COORDINATOR))
    definitions = {
        node.name
        for node in owner.body
        if isinstance(node, (ast.FunctionDef, ast.AsyncFunctionDef, ast.ClassDef))
    }
    coordinator_imports = {
        name
        for node in coordinator.body
        if isinstance(node, ast.ImportFrom)
        and node.module is not None
        and node.module.endswith("electrical_netlist_contract_replay")
        for item in node.names
        for name in (item.name,)
    }
    assert line_count(OWNER) < IMPLEMENTATION_MAX_LINES
    assert {
        "retained_grounding_checks",
        "_retained_protocol_checks",
        "_retained_electrical_limit_checks",
        "_retained_rs485_checks",
        "_retained_control_input_checks",
        "_retained_power_connectivity_checks",
        "retained_post_pcb_netlist_checks",
    } <= definitions
    assert coordinator_imports == {
        "retained_grounding_checks",
        "retained_post_pcb_netlist_checks",
    }
    assert not any(
        isinstance(node, ast.ImportFrom)
        and node.module is not None
        and node.module.endswith(
            (
                "can_termination_contract",
                "component_power_ratings",
                "component_voltage_ratings",
                "connector_contact_ratings",
                "control_input_checks",
                "digital_peer_voltages",
                "i2c_pullup_contract",
                "mosfet_stress",
                "power_connectivity",
                "rs485_heuristics",
                "serial_heuristics",
                "spi_contract",
                "usb_c_contract",
            )
        )
        for node in coordinator.body
    )


def test_live_capture_and_retained_replay_share_contract_netlist_policy() -> None:
    coordinator = ast.parse(COORDINATOR.read_text(), filename=str(COORDINATOR))
    runner = ast.parse(LIVE_RUNNER.read_text(), filename=str(LIVE_RUNNER))
    coordinator_uses = [
        node
        for node in ast.walk(coordinator)
        if isinstance(node, ast.Attribute) and node.attr == "requires_schematic_netlist"
    ]
    runner_uses = [
        node
        for node in ast.walk(runner)
        if isinstance(node, ast.Attribute) and node.attr == "requires_schematic_netlist"
    ]
    replay = ast.parse(OWNER.read_text(), filename=str(OWNER))
    assert len(coordinator_uses) == 1
    assert len(runner_uses) == 1
    assert not any(
        isinstance(node, (ast.FunctionDef, ast.AsyncFunctionDef))
        and node.name == "retained_contract_requires_netlist"
        for node in replay.body
    )


def test_coordinator_keeps_report_check_order_across_typed_stages() -> None:
    tree = ast.parse(COORDINATOR.read_text(), filename=str(COORDINATOR))
    function = next(
        node
        for node in tree.body
        if isinstance(node, ast.FunctionDef) and node.name == "retained_electrical_contract_checks"
    )
    call_order = [
        node.func.id
        for node in sorted(
            (
                item
                for item in ast.walk(function)
                if isinstance(item, ast.Call) and isinstance(item.func, ast.Name)
            ),
            key=lambda item: item.lineno,
        )
    ]
    expected_order = (
        "retained_grounding_checks",
        "replay_retained_pcb_evidence",
        "retained_post_pcb_netlist_checks",
        "retained_test_access_checks",
        "power_budget_checks",
    )
    indexes = tuple(call_order.index(name) for name in expected_order)
    assert indexes == tuple(sorted(indexes))
    call_lines = {
        node.func.id: node.lineno
        for node in ast.walk(function)
        if isinstance(node, ast.Call) and isinstance(node.func, ast.Name)
    }
    high_frequency_matches = [
        node
        for node in ast.walk(function)
        if isinstance(node, ast.Match)
        and isinstance(node.subject, ast.Attribute)
        and node.subject.attr == "high_frequency"
    ]
    assert len(high_frequency_matches) == 1
    assert (
        call_lines["retained_test_access_checks"]
        < high_frequency_matches[0].lineno
        < call_lines["power_budget_checks"]
    )


def test_netlist_replay_stages_follow_report_order() -> None:
    tree = ast.parse(OWNER.read_text(), filename=str(OWNER))
    function = next(
        node
        for node in tree.body
        if isinstance(node, ast.FunctionDef) and node.name == "retained_post_pcb_netlist_checks"
    )
    stage_order = [
        node.func.id
        for node in sorted(
            (
                item
                for item in ast.walk(function)
                if isinstance(item, ast.Call)
                and isinstance(item.func, ast.Name)
                and item.func.id.startswith("_retained_")
            ),
            key=lambda item: item.lineno,
        )
    ]
    assert stage_order == [
        "_retained_protocol_checks",
        "_retained_electrical_limit_checks",
        "_retained_rs485_checks",
        "_retained_control_input_checks",
        "_retained_power_connectivity_checks",
    ]
    expected_fields = {
        "_retained_protocol_checks": (
            "pin_connectivity",
            "i2c_pullups",
            "can_termination",
            "usb_c",
            "spi",
            "serial_peers",
        ),
        "_retained_electrical_limit_checks": (
            "digital_peer_voltages",
            "component_voltage_ratings",
            "component_power_ratings",
            "connector_contact_ratings",
            "mosfet_stress",
        ),
        "_retained_rs485_checks": ("rs485",),
        "_retained_control_input_checks": ("control_inputs",),
        "_retained_power_connectivity_checks": ("power_connectivity",),
    }
    actual_fields: dict[str, tuple[str, ...]] = {}
    for stage_name in stage_order:
        stage = next(
            node
            for node in tree.body
            if isinstance(node, ast.FunctionDef) and node.name == stage_name
        )
        matches = sorted(
            (
                node
                for node in ast.walk(stage)
                if isinstance(node, ast.Match)
                and isinstance(node.subject, ast.Attribute)
                and isinstance(node.subject.value, ast.Name)
                and node.subject.value.id == "contract"
            ),
            key=lambda node: node.lineno,
        )
        actual_fields[stage_name] = tuple(node.subject.attr for node in matches)
    assert actual_fields == expected_fields


def test_native_verifier_replays_only_electrical_checks_in_its_native_summary() -> None:
    native_tree = ast.parse(NATIVE_VERIFIER.read_text(), filename=str(NATIVE_VERIFIER))
    native_function = next(
        node
        for node in native_tree.body
        if isinstance(node, ast.FunctionDef) and node.name == "verify_native"
    )
    call_names = {
        node.func.id
        for node in ast.walk(native_function)
        if isinstance(node, ast.Call) and isinstance(node.func, ast.Name)
    }
    forbidden_imports = {
        "can_termination_checks",
        "control_input_checks",
        "i2c_pullup_checks",
        "power_connectivity_checks",
        "rs485_checks",
        "evaluate_test_access_checks",
        "pcb_accessibility_checks",
    }
    imported_names = {
        alias.name
        for node in native_tree.body
        if isinstance(node, ast.ImportFrom)
        for alias in node.names
    }

    assert {"load_analysis", "grounding_checks"} <= call_names
    assert not (call_names & forbidden_imports)
    assert not (imported_names & forbidden_imports)
    assert "validate_retained_test_access" not in {
        node.name
        for node in native_tree.body
        if isinstance(node, (ast.FunctionDef, ast.AsyncFunctionDef))
    }

    coordinator = ast.parse(COORDINATOR.read_text(), filename=str(COORDINATOR))
    coordinator_imports = {
        alias.name
        for node in coordinator.body
        if isinstance(node, ast.ImportFrom)
        and node.module is not None
        and node.module.endswith("electrical_netlist_contract_replay")
        for alias in node.names
    }
    assert "retained_post_pcb_netlist_checks" in coordinator_imports
    assert "retained_test_access_checks" in {
        node.name
        for node in coordinator.body
        if isinstance(node, (ast.FunctionDef, ast.AsyncFunctionDef))
    }


def test_release_routes_declared_electrical_contracts_to_full_replay() -> None:
    for path, function_name in (
        (RELEASE_VERIFIER, "check"),
        (RELEASE_PREPARATION, "_prepare_request"),
    ):
        tree = ast.parse(path.read_text(), filename=str(path))
        operation = next(
            node
            for node in tree.body
            if isinstance(node, ast.FunctionDef) and node.name == function_name
        )
        call_names = {
            node.func.id
            for node in ast.walk(operation)
            if isinstance(node, ast.Call) and isinstance(node.func, ast.Name)
        }
        assert {"required_projects", "verify_native", "verify_electrical"} <= call_names, path


def test_retained_replay_returns_a_named_result_instead_of_a_positional_tuple() -> None:
    coordinator = ast.parse(COORDINATOR.read_text(), filename=str(COORDINATOR))
    verifier = ast.parse(VERIFIER.read_text(), filename=str(VERIFIER))
    result = next(
        node
        for node in coordinator.body
        if isinstance(node, ast.ClassDef) and node.name == "RetainedElectricalContractReplay"
    )
    fields = {
        node.target.id
        for node in result.body
        if isinstance(node, ast.AnnAssign) and isinstance(node.target, ast.Name)
    }
    replay = next(
        node
        for node in coordinator.body
        if isinstance(node, ast.FunctionDef) and node.name == "retained_electrical_contract_checks"
    )
    verifier_calls = [
        node
        for node in ast.walk(verifier)
        if isinstance(node, ast.Call)
        and isinstance(node.func, ast.Name)
        and node.func.id == "retained_electrical_contract_checks"
    ]
    assert replay.returns is not None
    assert isinstance(replay.returns, ast.Name)
    assert replay.returns.id == "RetainedElectricalContractReplay"
    assert fields == {
        "checks",
        "requires_pcb_connectivity",
        "native_netlist_identity",
    }
    assert len(verifier_calls) == 1


def test_netlist_admission_follows_authored_required_mode() -> None:
    not_applicable = AnalysisNotApplicable(
        mode="not_applicable",
        reason="Synthetic model omits schematic checks",
    )
    base = ElectricalAnalysisContract(
        project_id="synthetic-board",
        ngspice_version="47.0",
        grounding=not_applicable,
        power=not_applicable,
        high_frequency=not_applicable,
    )
    assert not base.requires_schematic_netlist
    required = GroundingAnalysis(
        basis="Synthetic required grounding review",
        domains=(GroundDomain(net="GND", pins=("J1.1",)),),
    )
    contract = base.model_copy(update={"grounding": required})
    assert contract.requires_schematic_netlist


def test_required_pcb_returns_do_not_request_a_schematic_netlist() -> None:
    not_applicable = AnalysisNotApplicable(
        mode="not_applicable",
        reason="Synthetic model omits schematic checks",
    )
    base = ElectricalAnalysisContract(
        project_id="synthetic-board",
        ngspice_version="47.0",
        grounding=not_applicable,
        power=not_applicable,
        high_frequency=not_applicable,
    )
    returns = PcbReturnPathsAnalysis(
        basis="Synthetic PCB return review",
        domains=(
            PcbReturnDomainRequirement(
                id="logic-return",
                basis="Two pads share the reviewed return net",
                topology="direct",
                endpoints=(
                    PcbReturnEndpointRequirement(
                        pad="J1.1", net="GND", footprint="Connector_PinHeader_2.54mm:PinHeader_1x01"
                    ),
                    PcbReturnEndpointRequirement(
                        pad="J2.1", net="GND", footprint="Connector_PinHeader_2.54mm:PinHeader_1x01"
                    ),
                ),
            ),
        ),
    )
    contract = base.model_copy(update={"pcb_return_paths": returns})
    assert not contract.requires_schematic_netlist
