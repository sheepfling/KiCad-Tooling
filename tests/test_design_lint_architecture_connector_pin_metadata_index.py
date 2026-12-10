"""Guard source ownership for shared generic-connector pin metadata."""

from __future__ import annotations

import ast

import pytest

from tests.lint_architecture_support import HWREPO, IMPLEMENTATION_MAX_LINES, line_count

pytestmark = [pytest.mark.architecture, pytest.mark.design_lint, pytest.mark.interface_lint]

_SCANNERS = (
    "can_generic_connector_candidates.py",
    "debug_connector_candidates.py",
    "ethernet_generic_connector_candidates.py",
    "rs485_generic_connector_candidates.py",
    "serial_generic_connector_candidates.py",
    "spi_generic_connector_candidates.py",
    "two_wire_generic_connector_candidates.py",
)
_ENDPOINT_SCANNERS = {
    "can_generic_connector_candidates.py": "_recognized_can_endpoint_pairs",
    "debug_connector_candidates.py": "_recognized_debug_endpoint_pairs",
    "ethernet_generic_connector_candidates.py": "_recognized_ethernet_endpoint_pairs",
    "rs485_generic_connector_candidates.py": "_recognized_endpoint_pairs",
    "serial_generic_connector_candidates.py": "_recognized_serial_endpoint_pairs",
    "spi_generic_connector_candidates.py": "_recognized_spi_endpoint_triads",
    "two_wire_generic_connector_candidates.py": "_recognized_endpoint_pairs",
}


def test_protocol_scanners_keep_pin_metadata_in_one_source_bound_index() -> None:
    owner = HWREPO / "connector_pin_metadata.py"
    assert owner.is_file()
    assert line_count(owner) < IMPLEMENTATION_MAX_LINES

    for name in _SCANNERS:
        source = HWREPO / name
        tree = ast.parse(source.read_text(encoding="utf-8"), filename=source.name)
        imports = {
            (node.module, alias.name)
            for node in ast.walk(tree)
            if isinstance(node, ast.ImportFrom)
            for alias in node.names
        }
        assert {
            ("connector_pin_metadata", "ConnectorPinMetadataIndexes"),
            ("connector_pin_metadata", "connector_pin_metadata_matches_inventory"),
        } <= imports

        index_builds = [
            node
            for node in ast.walk(tree)
            if isinstance(node, ast.Call)
            and isinstance(node.func, ast.Name)
            and node.func.id == "ConnectorPinMetadataIndexes"
            and len(node.args) == 1
            and isinstance(node.args[0], ast.Name)
            and node.args[0].id == "observed"
        ]
        assert index_builds, f"{name} must index the admitted netlist"

        matches = [
            node
            for node in ast.walk(tree)
            if isinstance(node, ast.Call)
            and isinstance(node.func, ast.Name)
            and node.func.id == "connector_pin_metadata_matches_inventory"
        ]
        assert matches
        assert all(
            len(node.args) == 3
            and isinstance(node.args[2], ast.Name)
            and node.args[2].id == "pin_metadata"
            for node in matches
        ), f"{name} must pass the source-bound index intact"

        endpoint_name = _ENDPOINT_SCANNERS[name]
        endpoint = next(
            node
            for node in ast.walk(tree)
            if isinstance(node, ast.FunctionDef) and node.name == endpoint_name
        )
        endpoint_parameter = next(
            (
                arg
                for arg in (*endpoint.args.args, *endpoint.args.kwonlyargs)
                if arg.arg == "pin_metadata"
            ),
            None,
        )
        assert endpoint_parameter is not None
        assert endpoint_parameter.annotation is not None
        assert ast.unparse(endpoint_parameter.annotation) == "ConnectorPinMetadataIndexes"
        endpoint_calls = [
            node
            for node in ast.walk(tree)
            if isinstance(node, ast.Call)
            and isinstance(node.func, ast.Name)
            and node.func.id == endpoint_name
        ]
        assert endpoint_calls
        assert all(
            sum(isinstance(arg, ast.Name) and arg.id == "pin_metadata" for arg in node.args)
            + sum(
                keyword.arg == "pin_metadata"
                and isinstance(keyword.value, ast.Name)
                and keyword.value.id == "pin_metadata"
                for keyword in node.keywords
            )
            == 1
            for node in endpoint_calls
        ), f"{name} must route metadata indexes intact to endpoint analysis"
