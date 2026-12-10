"""Validate rule catalog references and focused fixture selection metadata."""

from __future__ import annotations

import ast
from pathlib import Path

import pytest

from kicad_tooling.hwrepo.design_lint import rule_catalog
from tests.test_design_lint_catalog_fixtures import _PARITY_FIXTURES_BY_RULE

pytestmark = [pytest.mark.design_lint, pytest.mark.architecture]

_THEME_OWNER_PREFIXES = {
    "components": (
        "component_",
        "crystal_",
        "design_lint_component_",
        "led_",
        "mosfet_",
        "oscillator_",
        "rc_filter",
        "stm32_pin_map",
        "two_pin_",
    ),
    "connectors": ("connector_", "design_lint_connectors_"),
    "interfaces": (
        "bus_",
        "can_",
        "control_input_",
        "debug_connector_",
        "design_lint_interfaces_",
        "differential_pair_",
        "digital_peer_voltage_",
        "ethernet_",
        "external_protection",
        "i2c_",
        "i3c_",
        "open_drain_",
        "rs485_",
        "serial_",
        "signal_dividers",
        "spi_",
        "usb_",
    ),
    "power": ("design_lint_power_", "net_dc_reference", "power_", "regulator_"),
    "returns": ("component_return_", "connector_return_", "return_nets"),
    "schematic": ("schematic_",),
    "pcb": ("design_lint_pcb_", "pcb_"),
}
_SHARED_PREDICATE_FACADES = frozenset(
    {
        "bus_heuristics.py",
        "control_inputs.py",
        "design_lint.py",
        "design_lint_candidate_aggregation.py",
        "design_lint_evaluation_candidates.py",
        "design_lint_evaluation_preparation.py",
        "design_lint_evaluator.py",
        "digital_peer_voltage_review.py",
        "pcb_drc_coverage.py",
        "pcb_return_paths.py",
        "pcb_switching_loops.py",
        "schematic_geometry.py",
        "serial_peer_reference_review.py",
        "usb_peer_reference_review.py",
    }
)


@pytest.mark.parity_lint
def test_cli_mcp_fault_and_control_parity_is_reachable_by_rule_selector() -> None:
    """Keep cross-surface fault/control cases visible to focused lint gates."""
    rules = {entry.rule_id: entry for entry in rule_catalog().rules}
    for rule_id, expected_fields in _PARITY_FIXTURES_BY_RULE.items():
        entry = rules[rule_id]
        for field, references in expected_fields.items():
            catalogued = set(getattr(entry, field))
            assert set(references) <= catalogued, (
                f"{rule_id}: {field} omits CLI/MCP fixture references "
                f"{sorted(set(references) - catalogued)}"
            )


def test_catalog_implementation_references_resolve_to_sources_or_fixtures() -> None:
    repository = Path(__file__).resolve().parents[1]
    for rule in rule_catalog().rules:
        for reference in rule.implementation_refs:
            target, separator, symbol = reference.partition("#")
            target_path = (
                repository / target
                if "/" in target
                else repository.joinpath(*target.split(".")).with_suffix(".py")
            )
            assert target_path.is_file(), f"{rule.rule_id}: missing implementation {target}"
            if not separator or target_path.suffix != ".py":
                continue
            module = ast.parse(target_path.read_text(encoding="utf-8"))
            names = {
                node.name
                for node in module.body
                if isinstance(node, (ast.AsyncFunctionDef, ast.ClassDef, ast.FunctionDef))
            }
            names.update(
                alias.asname or alias.name
                for node in module.body
                if isinstance(node, ast.ImportFrom)
                for alias in node.names
            )
            assert symbol in names, (
                f"{rule.rule_id}: {reference} does not resolve to a top-level source symbol"
            )


@pytest.mark.rule_gate_integrity
def test_active_rule_owner_is_a_local_predicate_in_its_theme_family() -> None:
    repository = Path(__file__).resolve().parents[1]
    violations: list[str] = []
    for rule in rule_catalog().rules:
        target, separator, symbol = rule.implementation_owner.partition("#")
        if not separator:
            violations.append(f"{rule.rule_id}: owner must name a module and function")
            continue
        target_path = (
            repository / target
            if "/" in target
            else repository.joinpath(*target.split(".")).with_suffix(".py")
        )
        module_name = target_path.stem
        allowed_prefixes = _THEME_OWNER_PREFIXES.get(rule.theme, ())
        if not any(module_name.startswith(prefix) for prefix in allowed_prefixes):
            violations.append(
                f"{rule.rule_id}: {rule.theme} predicate owner is outside its theme module family: "
                f"{target_path.relative_to(repository).as_posix()}"
            )
        if target_path.name in _SHARED_PREDICATE_FACADES:
            violations.append(
                f"{rule.rule_id}: shared facade or dispatcher cannot own a predicate: {target}"
            )
        if not target_path.is_file():
            violations.append(f"{rule.rule_id}: missing predicate owner module: {target}")
            continue
        module = ast.parse(target_path.read_text(encoding="utf-8"))
        local_functions = {
            node.name
            for node in module.body
            if isinstance(node, (ast.AsyncFunctionDef, ast.FunctionDef))
        }
        if symbol not in local_functions:
            violations.append(
                f"{rule.rule_id}: {rule.implementation_owner} must name a function defined "
                "in the owner module, not an imported re-export or class"
            )

    assert not violations, "Invalid active predicate owners:\n" + "\n".join(violations)


def test_every_rule_fixture_module_has_design_lint_selection_marker() -> None:
    repository = Path(__file__).resolve().parents[1]
    for rule in rule_catalog().rules:
        for field in ("fault_fixtures", "valid_control_fixtures", "metamorphic_fixtures"):
            for fixture in getattr(rule, field):
                module_name = ".".join(fixture.split(".")[:2])
                module_path = repository.joinpath(*module_name.split(".")).with_suffix(".py")
                module = ast.parse(module_path.read_text(encoding="utf-8"))
                assignment = next(
                    (
                        node
                        for node in module.body
                        if isinstance(node, ast.Assign)
                        and any(
                            isinstance(target, ast.Name) and target.id == "pytestmark"
                            for target in node.targets
                        )
                    ),
                    None,
                )
                assert assignment is not None, f"{rule.rule_id}: {module_path} is not tagged"
                markers = {
                    node.attr
                    for node in ast.walk(assignment.value)
                    if isinstance(node, ast.Attribute)
                    and node.attr == "design_lint"
                    and isinstance(node.value, ast.Attribute)
                    and node.value.attr == "mark"
                    and isinstance(node.value.value, ast.Name)
                    and node.value.value.id == "pytest"
                }
                assert "design_lint" in markers, (
                    f"{rule.rule_id}: {module_path} lacks the design_lint marker"
                )
