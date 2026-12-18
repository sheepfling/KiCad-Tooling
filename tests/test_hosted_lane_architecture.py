"""Track legacy hosted lane decomposition without allowing new god functions."""

from __future__ import annotations

import ast
import json
from pathlib import Path
from types import MappingProxyType

import pytest

import kicad_tooling.ci_hosted as hosted_coordinator
import kicad_tooling.ci_hosted_electrical_lane as hosted_electrical_lane
import kicad_tooling.ci_hosted_planning as hosted_planning
import kicad_tooling.ci_hosted_support as hosted_support

pytestmark = [pytest.mark.design_lint, pytest.mark.architecture]

REPO_ROOT = Path(__file__).resolve().parents[1]
COORDINATOR = REPO_ROOT / "kicad_tooling" / "ci_hosted.py"
CONNECTOR_RETURN_COORDINATOR = REPO_ROOT / "kicad_tooling" / "ci_hosted_connector_return_lane.py"
CONNECTOR_RETURN_MODULES = REPO_ROOT / "kicad_tooling"
DIGITAL_PEER_COORDINATOR = REPO_ROOT / "kicad_tooling" / "ci_hosted_digital_peer_lane.py"
DIGITAL_PEER_MODULES = REPO_ROOT / "kicad_tooling"
SWITCHING_LOOP_COORDINATOR = REPO_ROOT / "kicad_tooling" / "ci_hosted_pcb_switching_loop_lane.py"
SWITCHING_LOOP_MODULES = REPO_ROOT / "kicad_tooling"
PCB_RETURN_COORDINATOR = REPO_ROOT / "kicad_tooling" / "ci_hosted_pcb_return_lane.py"
PCB_RETURN_MODULES = REPO_ROOT / "kicad_tooling"
LARGER_THEME_LANES = MappingProxyType(
    {
        "usb_c_port_fixture_lane": "ci_hosted_usb_c_ports.py",
        "ic_rail_capacitor_fixture_lane": "ci_hosted_ic_rail_capacitors.py",
        "power_pin_net_role_fixture_lane": "ci_hosted_power_pin_net_roles.py",
        "power_sequence_fixture_lane": "ci_hosted_power_sequences.py",
        "open_drain_bias_fixture_lane": "ci_hosted_open_drain_bias.py",
        "open_drain_control_voltage_fixture_lane": "ci_hosted_open_drain_control_voltage.py",
    }
)
LEGACY_CEILINGS = Path(__file__).with_name("hosted_lane_line_ceilings.json")
MODULE_SIZE_CEILINGS = Path(__file__).with_name("python_module_line_ceilings.json")
FUNCTION_LIMIT = 500


def _lane_lengths() -> dict[str, int]:
    tree = ast.parse(COORDINATOR.read_text(encoding="utf-8"))
    lengths = {
        node.name: node.end_lineno - node.lineno + 1
        for node in tree.body
        if isinstance(node, (ast.FunctionDef, ast.AsyncFunctionDef)) and node.name.endswith("_lane")
    }
    for node in tree.body:
        if not isinstance(node, ast.ImportFrom):
            continue
        for alias in node.names:
            name = alias.asname or alias.name
            is_public_lane = alias.asname in (None, alias.name) and name in LARGER_THEME_LANES
            is_legacy_return_lane = name == "pcb_return_fixture_lane"
            if is_public_lane or is_legacy_return_lane:
                lengths[name] = 1
    return lengths


def test_oversized_hosted_lanes_are_legacy_and_must_shrink() -> None:
    ceilings = json.loads(LEGACY_CEILINGS.read_text(encoding="utf-8"))
    current = _lane_lengths()
    oversized = {name: length for name, length in current.items() if length >= FUNCTION_LIMIT}

    assert set(oversized) == set(ceilings), (
        "Keep new hosted lanes below 500 lines, and remove a legacy ceiling when its lane is split; "
        f"untracked={sorted(set(oversized) - set(ceilings))}, "
        f"stale={sorted(set(ceilings) - set(oversized))}"
    )
    growth = {
        name: {"current": oversized[name], "ceiling": ceilings[name]}
        for name in ceilings
        if oversized[name] > ceilings[name]
    }
    assert not growth, f"Shrink oversized hosted lanes; do not grow them: {growth}"


def test_hosted_theme_modules_and_functions_stay_below_review_limit() -> None:
    modules = sorted((REPO_ROOT / "kicad_tooling").glob("ci_hosted_*.py"))
    module_ceilings = json.loads(MODULE_SIZE_CEILINGS.read_text(encoding="utf-8"))["ceilings"]
    oversized_modules = {
        path.name: len(path.read_text(encoding="utf-8").splitlines())
        for path in modules
        if len(path.read_text(encoding="utf-8").splitlines())
        > module_ceilings.get(path.relative_to(REPO_ROOT).as_posix(), FUNCTION_LIMIT - 1)
    }
    oversized_functions = {}
    for path in modules:
        tree = ast.parse(path.read_text(encoding="utf-8"))
        oversized_functions.update(
            {
                f"{path.name}:{node.name}": node.end_lineno - node.lineno + 1
                for node in tree.body
                if isinstance(node, (ast.FunctionDef, ast.AsyncFunctionDef))
                and node.end_lineno - node.lineno + 1 >= FUNCTION_LIMIT
            }
        )

    assert not oversized_modules, (
        f"Hosted lane modules exceed their review ceilings: {oversized_modules}"
    )
    assert not oversized_functions, f"Split hosted theme functions: {oversized_functions}"


@pytest.mark.rule_gate_integrity
def test_connector_return_fixture_lane_is_split_by_theme() -> None:
    coordinator = ast.parse(CONNECTOR_RETURN_COORDINATOR.read_text(encoding="utf-8"))
    lane = next(
        node
        for node in coordinator.body
        if isinstance(node, ast.FunctionDef) and node.name == "connector_return_lint_fixture_lane"
    )
    focused_lane = next(
        node
        for node in coordinator.body
        if isinstance(node, ast.FunctionDef) and node.name == "numbered_pwm_return_fixture_lane"
    )
    ret_label_lane = next(
        node
        for node in coordinator.body
        if isinstance(node, ast.FunctionDef) and node.name == "ret_return_label_fixture_lane"
    )
    lane_lines = lane.end_lineno - lane.lineno + 1
    focused_lane_lines = focused_lane.end_lineno - focused_lane.lineno + 1
    ret_label_lane_lines = ret_label_lane.end_lineno - ret_label_lane.lineno + 1
    modules = sorted(CONNECTOR_RETURN_MODULES.glob("ci_hosted_connector_return_*.py"))
    oversized_modules = {
        path.name: len(path.read_text(encoding="utf-8").splitlines())
        for path in modules
        if len(path.read_text(encoding="utf-8").splitlines()) >= FUNCTION_LIMIT
    }

    assert lane_lines < 100, f"Keep the fixture lane as a coordinator: {lane_lines} lines"
    assert focused_lane_lines < 30, (
        f"Keep the numbered-return native lane focused: {focused_lane_lines} lines"
    )
    assert ret_label_lane_lines < 30, (
        f"Keep the RET-label native lane focused: {ret_label_lane_lines} lines"
    )
    assert "ci_hosted_connector_return_policy.py" in {path.name for path in modules}
    assert "ci_hosted_connector_return_domains.py" in {path.name for path in modules}
    assert not oversized_modules, (
        f"Split connector return modules by responsibility: {oversized_modules}"
    )
    assert "connector_return_lint_fixture_lane" not in _lane_lengths()


def test_digital_peer_fixture_lane_is_split_by_interface_theme() -> None:
    coordinator = ast.parse(DIGITAL_PEER_COORDINATOR.read_text(encoding="utf-8"))
    lane = next(
        node
        for node in coordinator.body
        if isinstance(node, ast.FunctionDef) and node.name == "digital_peer_fixture_lane"
    )
    lane_lines = lane.end_lineno - lane.lineno + 1
    modules = sorted(DIGITAL_PEER_MODULES.glob("ci_hosted_digital_peer_*.py"))
    oversized_modules = {
        path.name: len(path.read_text(encoding="utf-8").splitlines())
        for path in modules
        if len(path.read_text(encoding="utf-8").splitlines()) >= FUNCTION_LIMIT
    }

    assert lane_lines < 100, f"Keep the digital peer lane as a coordinator: {lane_lines} lines"
    assert len(modules) == 11, "Keep digital peer fixtures in named interface theme modules"
    assert not oversized_modules, (
        f"Split digital peer modules by responsibility: {oversized_modules}"
    )
    compatibility_entry = _lane_lengths()["digital_peer_fixture_lane"]
    assert compatibility_entry < 100, "Keep the ci_hosted compatibility entry point small"


def test_switching_loop_fixture_lane_separates_setup_and_geometry() -> None:
    coordinator = ast.parse(SWITCHING_LOOP_COORDINATOR.read_text(encoding="utf-8"))
    lane = next(
        node
        for node in coordinator.body
        if isinstance(node, ast.FunctionDef) and node.name == "run_switching_loop_fixture_lane"
    )
    lane_lines = lane.end_lineno - lane.lineno + 1
    modules = sorted(SWITCHING_LOOP_MODULES.glob("ci_hosted_pcb_switching_loop_*.py"))
    oversized_modules = {
        path.name: len(path.read_text(encoding="utf-8").splitlines())
        for path in modules
        if len(path.read_text(encoding="utf-8").splitlines()) >= FUNCTION_LIMIT
    }

    assert lane_lines < 50, f"Keep the switching-loop lane as a coordinator: {lane_lines} lines"
    assert len(modules) == 3, "Separate switching-loop setup, checks, and coordination"
    assert not oversized_modules, f"Keep switching-loop modules reviewable: {oversized_modules}"
    compatibility_entry = _lane_lengths()["pcb_switching_loop_fixture_lane"]
    assert compatibility_entry < 100, "Keep the ci_hosted compatibility entry point small"


def test_pcb_return_fixture_lane_separates_native_evidence_themes() -> None:
    coordinator = ast.parse(PCB_RETURN_COORDINATOR.read_text(encoding="utf-8"))
    lane = next(
        node
        for node in coordinator.body
        if isinstance(node, ast.FunctionDef) and node.name == "run_pcb_return_fixture_lane"
    )
    lane_lines = lane.end_lineno - lane.lineno + 1
    modules = sorted(PCB_RETURN_MODULES.glob("ci_hosted_pcb_return_*.py"))
    oversized_modules = {
        path.name: len(path.read_text(encoding="utf-8").splitlines())
        for path in modules
        if len(path.read_text(encoding="utf-8").splitlines()) >= FUNCTION_LIMIT
    }

    assert lane_lines < 50, f"Keep the PCB return lane as a coordinator: {lane_lines} lines"
    assert {path.name for path in modules} == {
        "ci_hosted_pcb_return_case.py",
        "ci_hosted_pcb_return_context.py",
        "ci_hosted_pcb_return_evidence.py",
        "ci_hosted_pcb_return_lane.py",
        "ci_hosted_pcb_return_resilience.py",
        "ci_hosted_pcb_return_via_geometry.py",
    }, "Separate PCB return setup, case evaluation, and evidence themes"
    assert not oversized_modules, f"Keep PCB return modules reviewable: {oversized_modules}"
    compatibility_entry = _lane_lengths()["pcb_return_fixture_lane"]
    assert compatibility_entry < 100, "Keep the ci_hosted compatibility entry point small"


@pytest.mark.parametrize(("lane_name", "module_name"), LARGER_THEME_LANES.items())
def test_large_hosted_fixture_lanes_live_in_bounded_theme_modules(
    lane_name: str, module_name: str
) -> None:
    module_path = REPO_ROOT / "kicad_tooling" / module_name
    tree = ast.parse(module_path.read_text(encoding="utf-8"))
    lane = next(
        node for node in tree.body if isinstance(node, ast.FunctionDef) and node.name == lane_name
    )
    module_lines = len(module_path.read_text(encoding="utf-8").splitlines())
    lane_lines = lane.end_lineno - lane.lineno + 1

    assert module_lines < FUNCTION_LIMIT, f"Keep {module_name} bounded: {module_lines} lines"
    assert lane_lines < FUNCTION_LIMIT, f"Keep {lane_name} bounded: {lane_lines} lines"
    assert _lane_lengths()[lane_name] < 100, "Keep the ci_hosted entry point small"


def test_hosted_log_support_has_one_owner_and_a_compatible_coordinator_export() -> None:
    support_path = REPO_ROOT / "kicad_tooling" / "ci_hosted_support.py"
    coordinator_path = REPO_ROOT / "kicad_tooling" / "ci_hosted.py"
    support = ast.parse(support_path.read_text(encoding="utf-8"), filename=support_path.name)
    coordinator = ast.parse(
        coordinator_path.read_text(encoding="utf-8"), filename=coordinator_path.name
    )
    support_classes = {node.name for node in support.body if isinstance(node, ast.ClassDef)}
    coordinator_imports = {
        alias.name
        for node in coordinator.body
        if isinstance(node, ast.ImportFrom) and node.module == "ci_hosted_support"
        for alias in node.names
    }
    legacy_internal_imports: list[str] = []
    for source in sorted((REPO_ROOT / "kicad_tooling").rglob("*.py")):
        tree = ast.parse(source.read_text(encoding="utf-8"), filename=source.name)
        for node in ast.walk(tree):
            if (
                isinstance(node, ast.ImportFrom)
                and node.module == "ci_hosted"
                and any(alias.name in {"HostedLog", "HostedCommandError"} for alias in node.names)
            ):
                legacy_internal_imports.append(source.relative_to(REPO_ROOT).as_posix())

    assert support_classes == {"HostedCommandError", "HostedLog"}
    assert coordinator_imports == support_classes
    assert not legacy_internal_imports, (
        "Hosted fixture modules should import shared logging support from its owner: "
        f"{legacy_internal_imports}"
    )

    assert hosted_coordinator.HostedCommandError is hosted_support.HostedCommandError
    assert hosted_coordinator.HostedLog is hosted_support.HostedLog


def test_hosted_planning_has_one_owner_and_compatible_coordinator_exports() -> None:
    planning_path = REPO_ROOT / "kicad_tooling" / "ci_hosted_planning.py"
    planning_tree = ast.parse(
        planning_path.read_text(encoding="utf-8"), filename=planning_path.name
    )
    coordinator_tree = ast.parse(COORDINATOR.read_text(encoding="utf-8"), filename=COORDINATOR.name)
    owner_functions = {
        node.name for node in planning_tree.body if isinstance(node, ast.FunctionDef)
    }
    coordinator_functions = {
        node.name for node in coordinator_tree.body if isinstance(node, ast.FunctionDef)
    }
    planning_imports = {
        alias.name
        for node in coordinator_tree.body
        if isinstance(node, ast.ImportFrom) and node.module == "ci_hosted_planning"
        for alias in node.names
    }

    assert len(planning_path.read_text(encoding="utf-8").splitlines()) < FUNCTION_LIMIT
    assert owner_functions == {"plan_scope", "write_action_outputs"}
    assert not owner_functions & coordinator_functions
    assert planning_imports == owner_functions
    assert hosted_coordinator.plan_scope is hosted_planning.plan_scope
    assert hosted_coordinator.write_action_outputs is hosted_planning.write_action_outputs


def test_hosted_electrical_lane_has_one_owner_and_compatible_coordinator_exports() -> None:
    lane_path = REPO_ROOT / "kicad_tooling" / "ci_hosted_electrical_lane.py"
    lane_tree = ast.parse(lane_path.read_text(encoding="utf-8"), filename=lane_path.name)
    coordinator_tree = ast.parse(COORDINATOR.read_text(encoding="utf-8"), filename=COORDINATOR.name)
    owner_functions = {node.name for node in lane_tree.body if isinstance(node, ast.FunctionDef)}
    coordinator_functions = {
        node.name for node in coordinator_tree.body if isinstance(node, ast.FunctionDef)
    }
    lane_imports = {
        alias.name
        for node in coordinator_tree.body
        if isinstance(node, ast.ImportFrom) and node.module == "ci_hosted_electrical_lane"
        for alias in node.names
    }

    assert len(lane_path.read_text(encoding="utf-8").splitlines()) < FUNCTION_LIMIT
    assert owner_functions == {"electrical_lane", "project_simulator"}
    assert not owner_functions & coordinator_functions
    assert lane_imports == owner_functions
    assert hosted_coordinator.electrical_lane is hosted_electrical_lane.electrical_lane
    assert hosted_coordinator.project_simulator is hosted_electrical_lane.project_simulator
