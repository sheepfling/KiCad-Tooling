"""Keep peer checks on the canonical native pin-function view."""

from __future__ import annotations

import ast

import pytest

from tests.lint_architecture_support import HWREPO, IMPLEMENTATION_MAX_LINES, line_count

pytestmark = [pytest.mark.architecture, pytest.mark.design_lint, pytest.mark.interface_lint]

_CONSUMERS = (
    ("peer_reference_assignments.py", "peer_reference_assignments"),
    ("can_peer_reference_scan.py", "scan_can_peer_references"),
    ("i2c_peer_reference_scan.py", "scan_i2c_peer_references"),
    ("serial_peer_reference_domains.py", "pin_index"),
    ("spi_peer_reference_scan.py", "scan_spi_peer_references"),
    ("component_peer_pin_scan.py", "scan_component_peer_pin_assignments"),
    ("connector_peer_pin_scan.py", "scan_connector_part_id_peer_pins"),
    ("connector_peer_pin_all_open.py", "all_open_generic_connector_peer_pin_candidates"),
    (
        "connector_footprint_peer_pins.py",
        "scan_connector_footprint_peer_pin_assignments",
    ),
    (
        "connector_footprint_peer_metadata.py",
        "connector_footprint_peer_pin_metadata_assignment_divergences",
    ),
    (
        "connector_footprint_peer_metadata_open.py",
        "connector_footprint_peer_pin_metadata_open_outliers",
    ),
    (
        "connector_footprint_peer_missing_metadata.py",
        "connector_footprint_peer_pin_missing_metadata_assignment_divergences",
    ),
    (
        "connector_footprint_peer_missing_metadata_open.py",
        "connector_footprint_peer_pin_missing_metadata_open_outliers",
    ),
    (
        "connector_footprint_peer_missing_metadata_all_open.py",
        "connector_footprint_peer_pin_missing_metadata_all_open",
    ),
)


def test_peer_services_share_the_typed_native_function_view() -> None:
    for module_name, function_name in _CONSUMERS:
        path = HWREPO / module_name
        tree = ast.parse(path.read_text(encoding="utf-8"), filename=module_name)
        function = next(
            node
            for node in tree.body
            if isinstance(node, ast.FunctionDef) and node.name == function_name
        )
        imports_owner = any(
            isinstance(node, ast.ImportFrom)
            and node.level == 1
            and node.module == "netlist_pin_assignments"
            and any(alias.name == "netlist_pin_function_index" for alias in node.names)
            for node in tree.body
        )
        calls_owner = sum(
            isinstance(node, ast.Call)
            and isinstance(node.func, ast.Name)
            and node.func.id == "netlist_pin_function_index"
            for node in ast.walk(function)
        )
        local_maps = [
            node
            for node in ast.walk(function)
            if isinstance(node, ast.DictComp)
            and any(
                isinstance(generator.iter, ast.Call)
                and isinstance(generator.iter.func, ast.Attribute)
                and generator.iter.func.attr == "items"
                and isinstance(generator.iter.func.value, ast.Attribute)
                and generator.iter.func.value.attr == "pin_functions"
                for generator in node.generators
            )
        ]

        assert line_count(path) < IMPLEMENTATION_MAX_LINES
        assert imports_owner, module_name
        assert calls_owner == 1, module_name
        assert not local_maps, module_name


def test_serial_peer_index_names_the_function_view_contract() -> None:
    path = HWREPO / "serial_peer_reference_types.py"
    tree = ast.parse(path.read_text(encoding="utf-8"), filename=path.name)
    index_class = next(
        node
        for node in tree.body
        if isinstance(node, ast.ClassDef) and node.name == "SerialPeerPinIndex"
    )
    field = next(
        node
        for node in index_class.body
        if isinstance(node, ast.AnnAssign)
        and isinstance(node.target, ast.Name)
        and node.target.id == "functions_by_pin_key"
    )

    assert isinstance(field.annotation, ast.Name)
    assert field.annotation.id == "NetlistPinFunctionIndex"


def test_peer_scans_pass_their_single_function_view_into_reference_evidence() -> None:
    consumers = (
        ("can_peer_reference_scan.py", "scan_can_peer_references"),
        ("i2c_peer_reference_scan.py", "scan_i2c_peer_references"),
        ("serial_peer_reference_domains.py", "reference_domain"),
        ("spi_peer_reference_scan.py", "scan_spi_peer_references"),
    )
    for module_name, function_name in consumers:
        path = HWREPO / module_name
        tree = ast.parse(path.read_text(encoding="utf-8"), filename=module_name)
        function = next(
            node
            for node in tree.body
            if isinstance(node, ast.FunctionDef) and node.name == function_name
        )
        evidence_calls = [
            node
            for node in ast.walk(function)
            if isinstance(node, ast.Call)
            and isinstance(node.func, ast.Name)
            and node.func.id == "peer_reference_assignments"
        ]

        assert len(evidence_calls) == 1, module_name
        assert any(
            keyword.arg == "functions_by_pin_key" for keyword in evidence_calls[0].keywords
        ), module_name
