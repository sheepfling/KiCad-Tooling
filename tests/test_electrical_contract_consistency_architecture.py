"""Guard named, read-only pin-assignment routes in contract consistency."""

from __future__ import annotations

import ast
import tomllib
from pathlib import Path

import pytest

pytestmark = [pytest.mark.architecture, pytest.mark.rule_gate_integrity]

_SOURCE = (
    Path(__file__).parents[1] / "kicad_tooling" / "hwrepo" / "electrical_contract_consistency.py"
)
_TREE = ast.parse(_SOURCE.read_text(encoding="utf-8"))
_FUNCTIONS = {
    node.name: node
    for node in _TREE.body
    if isinstance(node, (ast.FunctionDef, ast.AsyncFunctionDef))
}
_CLASSES = {node.name: node for node in _TREE.body if isinstance(node, ast.ClassDef)}
_ROOT = Path(__file__).parents[1]
_CONTRACT_MODELS = _ROOT / "kicad_tooling" / "hwrepo" / "electrical_analysis_contract_models.py"
_CONTRACT_MODELS_TREE = ast.parse(_CONTRACT_MODELS.read_text(encoding="utf-8"))


def _composed_assignment_owner_fields() -> dict[str, str]:
    function_sources = {
        alias.asname or alias.name: f"kicad_tooling/hwrepo/{node.module}.py"
        for node in _CONTRACT_MODELS_TREE.body
        if isinstance(node, ast.ImportFrom)
        and node.level == 1
        and node.module is not None
        and node.module.endswith("_contract_assignments")
        for alias in node.names
    }
    owners: dict[str, str] = {}
    for node in ast.walk(_CONTRACT_MODELS_TREE):
        if not isinstance(node, ast.Call) or not isinstance(node.func, ast.Name):
            continue
        source = function_sources.get(node.func.id)
        if source is None or not node.args:
            continue
        argument = node.args[0]
        if (
            isinstance(argument, ast.Attribute)
            and isinstance(argument.value, ast.Name)
            and argument.value.id == "self"
        ):
            owners[source] = argument.attr
    assert set(owners) == set(function_sources.values())
    return owners


def _behavior_tests_by_contract_field(fields: set[str]) -> dict[str, set[str]]:
    test_root = _ROOT / "tests"
    tests_by_field = {field: set() for field in fields}
    for path in test_root.glob("test_electrical_*_consistency.py"):
        tree = ast.parse(path.read_text(encoding="utf-8"))
        for node in ast.walk(tree):
            if not isinstance(node, ast.Call) or not isinstance(node.func, ast.Name):
                continue
            if node.func.id != "electrical_analysis_contract":
                continue
            for keyword in node.keywords:
                if keyword.arg in fields:
                    tests_by_field[keyword.arg].add(path.relative_to(_ROOT).as_posix())
    return tests_by_field


def _parameter_annotation(function_name: str, parameter_name: str) -> str:
    function = _FUNCTIONS[function_name]
    for argument in (*function.args.posonlyargs, *function.args.args, *function.args.kwonlyargs):
        if argument.arg == parameter_name:
            assert argument.annotation is not None
            return ast.unparse(argument.annotation)
    raise AssertionError(f"{function_name} has no {parameter_name} parameter")


def _return_annotation(function_name: str) -> str:
    function = _FUNCTIONS[function_name]
    assert function.returns is not None
    return ast.unparse(function.returns)


def _calls(function: ast.FunctionDef, name: str) -> bool:
    return any(
        isinstance(node, ast.Call) and ast.unparse(node.func) == name for node in ast.walk(function)
    )


@pytest.mark.parametrize(
    ("function_name", "parameter_name"),
    (
        ("_endpoint_grounding_conflicts", "grounding_nets"),
        ("_validate_rules_against_exact_nets", "assignments"),
        ("_first_rule_conflict", "assignments"),
        ("_rule_conflict", "assignments"),
        ("_with_endpoint_assignments", "assignments"),
    ),
)
def test_assignment_readers_accept_read_only_mapping_contracts(
    function_name: str, parameter_name: str
) -> None:
    assert _parameter_annotation(function_name, parameter_name).startswith(
        "Mapping[str, ExactPinNetAssignment]"
    )


def test_exact_assignment_builder_consumes_named_immutable_rows() -> None:
    assert _parameter_annotation("_unique_authored_assignments", "rows") == (
        "tuple[AuthoredPinNetAssignment, ...]"
    )


@pytest.mark.parametrize(
    "record_name",
    (
        "ExactPinNetAssignment",
        "AuthoredPinNetAssignment",
        "OptionalSourceGroupNetAssignment",
    ),
)
def test_assignment_records_are_named_frozen_dataclasses(record_name: str) -> None:
    record = _CLASSES[record_name]
    decorators = {
        keyword.arg: ast.unparse(keyword.value)
        for decorator in record.decorator_list
        if isinstance(decorator, ast.Call) and ast.unparse(decorator.func) == "dataclass"
        for keyword in decorator.keywords
    }
    assert decorators == {"frozen": "True", "slots": "True"}


@pytest.mark.parametrize(
    ("function_name", "value_type"),
    (
        ("_grounding_net_assignments", "ExactPinNetAssignment"),
        ("_power_connectivity_endpoint_assignments", "ExactPinNetAssignment"),
        ("_unique_authored_assignments", "AuthoredPinNetAssignment"),
    ),
)
def test_derived_assignment_maps_are_returned_read_only(
    function_name: str, value_type: str
) -> None:
    assert f"Mapping[str, {value_type}]" in _return_annotation(function_name)
    assert _calls(_FUNCTIONS[function_name], "MappingProxyType")


def test_contract_wires_explicit_pin_requirements_into_exact_map_consistency() -> None:
    model_path = (
        Path(__file__).parents[1]
        / "kicad_tooling"
        / "hwrepo"
        / "electrical_analysis_contract_models.py"
    )
    tree = ast.parse(model_path.read_text(encoding="utf-8"))
    calls = [
        node
        for node in ast.walk(tree)
        if isinstance(node, ast.Call)
        and ast.unparse(node.func) == "validate_exact_assignment_consistency"
    ]

    assert len(calls) == 1
    assert any(
        keyword.arg == "pin_connectivity" and ast.unparse(keyword.value) == "self.pin_connectivity"
        for keyword in calls[0].keywords
    )


def test_consistency_helpers_do_not_accept_mutable_mapping_arguments() -> None:
    assert not any(
        argument.annotation is not None and "MutableMapping[" in ast.unparse(argument.annotation)
        for function in _FUNCTIONS.values()
        for argument in (*function.args.posonlyargs, *function.args.args, *function.args.kwonlyargs)
    )


def test_assignment_routes_do_not_use_positional_tuple_shapes() -> None:
    assert not any(
        isinstance(node, ast.Subscript)
        and isinstance(node.slice, ast.Constant)
        and isinstance(node.slice.value, int)
        for node in ast.walk(_TREE)
    )
    assert not any(
        "dict[str, tuple[" in ast.unparse(node.annotation)
        for function in _FUNCTIONS.values()
        for node in (*function.args.posonlyargs, *function.args.args, *function.args.kwonlyargs)
        if node.annotation is not None
    )


def test_electrical_consistency_regressions_share_focused_fixture_support() -> None:
    test_root = Path(__file__).parent
    support = test_root / "electrical_contract_consistency_support.py"
    assert len(support.read_text(encoding="utf-8").splitlines()) < 500

    consumers = (
        "test_electrical_contract_consistency.py",
        "test_electrical_can_termination_consistency.py",
        "test_electrical_component_rating_consistency.py",
        "test_electrical_connector_rating_consistency.py",
        "test_electrical_control_input_consistency.py",
        "test_electrical_i2c_pullup_consistency.py",
        "test_electrical_mosfet_rating_consistency.py",
        "test_electrical_rs485_consistency.py",
        "test_electrical_serial_peer_consistency.py",
        "test_electrical_spi_consistency.py",
        "test_electrical_digital_peer_consistency.py",
        "test_electrical_usb_c_consistency.py",
    )
    for name in consumers:
        source = (test_root / name).read_text(encoding="utf-8")
        assert "tests.electrical_contract_consistency_support" in source
        assert "tests.test_electrical_contract_consistency import" not in source


def test_serial_peer_assignment_adapter_stays_focused_and_is_directly_composed() -> None:
    root = Path(__file__).parents[1]
    owner = root / "kicad_tooling" / "hwrepo" / "electrical_serial_peer_contract_assignments.py"
    assert len(owner.read_text(encoding="utf-8").splitlines()) < 500
    contract = (
        root / "kicad_tooling" / "hwrepo" / "electrical_analysis_contract_models.py"
    ).read_text(encoding="utf-8")
    assert "from .electrical_serial_peer_contract_assignments import" in contract
    assert "serial_peer_authored_pin_net_assignments(self.serial_peers)" in contract


def test_spi_assignment_adapter_stays_focused_and_is_directly_composed() -> None:
    root = Path(__file__).parents[1]
    owner = root / "kicad_tooling" / "hwrepo" / "electrical_spi_contract_assignments.py"
    assert len(owner.read_text(encoding="utf-8").splitlines()) < 500
    contract = (
        root / "kicad_tooling" / "hwrepo" / "electrical_analysis_contract_models.py"
    ).read_text(encoding="utf-8")
    assert "from .electrical_spi_contract_assignments import" in contract
    assert "spi_authored_pin_net_assignments(self.spi)" in contract


def test_digital_peer_voltage_adapter_stays_focused_and_is_directly_composed() -> None:
    root = Path(__file__).parents[1]
    owner = (
        root
        / "kicad_tooling"
        / "hwrepo"
        / "electrical_digital_peer_voltage_contract_assignments.py"
    )
    assert len(owner.read_text(encoding="utf-8").splitlines()) < 500
    contract = (
        root / "kicad_tooling" / "hwrepo" / "electrical_analysis_contract_models.py"
    ).read_text(encoding="utf-8")
    assert "from .electrical_digital_peer_voltage_contract_assignments import" in contract
    assert (
        "digital_peer_voltage_authored_pin_net_assignments(self.digital_peer_voltages)" in contract
    )


def test_composed_assignment_owners_have_behavior_and_source_test_routes() -> None:
    owner_fields = _composed_assignment_owner_fields()
    behavior_tests = _behavior_tests_by_contract_field(set(owner_fields.values()))
    relationships = tomllib.loads((_ROOT / "quality-gates.toml").read_text(encoding="utf-8"))[
        "checks"
    ]["source_test_coverage"]["relationships"]
    tests_by_source = {row["source"]: set(row["tests"]) for row in relationships}
    architecture_test = Path(__file__).relative_to(_ROOT).as_posix()

    for source, field in owner_fields.items():
        expected_tests = behavior_tests[field]
        assert expected_tests, f"no electrical consistency test exercises contract field {field!r}"
        declared_tests = tests_by_source.get(source)
        assert declared_tests is not None, f"missing source/test relationship for {source}"
        assert architecture_test in declared_tests, source
        assert expected_tests <= declared_tests, (source, sorted(expected_tests - declared_tests))
