"""Guard precise input types at retained-report and serialized JSON boundaries."""

from __future__ import annotations

import ast
from typing import get_type_hints

import pytest
from pydantic import JsonValue

from kicad_tooling.hwrepo.connectivity_view import _authored  # pyright: ignore[reportPrivateUsage]
from kicad_tooling.hwrepo.electrical_analysis_contract_models import ElectricalAnalysisContract
from kicad_tooling.hwrepo.hosted_governance_api import (
    _gh,  # pyright: ignore[reportPrivateUsage]
    parse_api_model,
)
from kicad_tooling.playtest_mcp import PlaytestHost
from tests.support import SOURCE_ROOT

pytestmark = pytest.mark.architecture


def _return_annotation(relative: str, name: str) -> str:
    source = (SOURCE_ROOT / relative).read_text(encoding="utf-8")
    for node in ast.walk(ast.parse(source, filename=relative)):
        if isinstance(node, ast.FunctionDef) and node.name == name:
            assert node.returns is not None
            return ast.unparse(node.returns)
    raise AssertionError(f"Function {name} is missing from {relative}")


def _imported_type_names(tree: ast.Module, names: set[str]) -> set[str]:
    result = set(names)
    typing_modules = {"typing", "typing_extensions", "collections.abc"}
    for node in ast.walk(tree):
        if isinstance(node, ast.ImportFrom) and node.module in typing_modules:
            for imported in node.names:
                if imported.name in names:
                    result.add(imported.asname or imported.name)
    return result


def _annotation_type_nodes(node: ast.AST, annotated_names: set[str]) -> tuple[ast.AST, ...]:
    values: list[ast.AST] = []

    def visit(child: ast.AST) -> None:
        if (
            isinstance(child, ast.Subscript)
            and ast.unparse(child.value).split(".")[-1] in annotated_names
        ):
            arguments = child.slice.elts if isinstance(child.slice, ast.Tuple) else (child.slice,)
            if arguments:
                visit(arguments[0])
            return
        values.append(child)
        for descendant in ast.iter_child_nodes(child):
            visit(descendant)

    visit(node)
    return tuple(values)


def _contains_any_annotation(
    node: ast.AST,
    any_names: set[str],
    annotated_names: set[str] | None = None,
) -> bool:
    type_nodes = _annotation_type_nodes(node, annotated_names or {"Annotated"})
    return any(
        (isinstance(child, ast.Name) and child.id in any_names)
        or (isinstance(child, ast.Attribute) and child.attr == "Any")
        for child in type_nodes
    )


def _contains_opaque_collection(
    node: ast.AST,
    collection_names: set[str],
    annotated_names: set[str] | None = None,
) -> bool:
    opaque_names = {"Any", "object"}
    type_nodes = _annotation_type_nodes(node, annotated_names or {"Annotated"})

    def has_opaque_value(value: ast.AST) -> bool:
        return any(
            (isinstance(child, ast.Name) and child.id in opaque_names)
            or (isinstance(child, ast.Attribute) and child.attr in opaque_names)
            for child in _annotation_type_nodes(value, annotated_names or {"Annotated"})
        )

    for child in type_nodes:
        if isinstance(child, ast.Name) and child.id in collection_names:
            # A bare collection annotation has no declared key or value type.
            parent_is_subscript = any(
                isinstance(parent, ast.Subscript) and parent.value is child for parent in type_nodes
            )
            if not parent_is_subscript:
                return True
        if isinstance(child, ast.Subscript):
            base = ast.unparse(child.value).split(".")[-1]
            if base in collection_names and has_opaque_value(child.slice):
                return True
    return False


def _canonical_collection_names() -> set[str]:
    return {
        "dict",
        "Dict",
        "Mapping",
        "MutableMapping",
        "DefaultDict",
        "OrderedDict",
        "Counter",
        "Collection",
        "Iterable",
        "Iterator",
        "Generator",
        "Deque",
        "KeysView",
        "ValuesView",
        "ItemsView",
        "Sequence",
        "MutableSequence",
        "list",
        "List",
        "tuple",
        "Tuple",
        "set",
        "Set",
        "MutableSet",
        "frozenset",
        "FrozenSet",
    }


def _annotations(tree: ast.Module) -> tuple[ast.AST, ...]:
    values: list[ast.AST] = []
    for node in ast.walk(tree):
        if isinstance(node, (ast.FunctionDef, ast.AsyncFunctionDef)):
            values.extend(
                argument.annotation
                for argument in (*node.args.posonlyargs, *node.args.args, *node.args.kwonlyargs)
                if argument.annotation is not None
            )
            if node.args.vararg is not None and node.args.vararg.annotation is not None:
                values.append(node.args.vararg.annotation)
            if node.args.kwarg is not None and node.args.kwarg.annotation is not None:
                values.append(node.args.kwarg.annotation)
            if node.returns is not None:
                values.append(node.returns)
        elif isinstance(node, ast.AnnAssign):
            values.append(node.annotation)
    return tuple(values)


def _json_value_names(tree: ast.Module) -> set[str]:
    result = {"JsonValue"}
    for node in ast.walk(tree):
        if not isinstance(node, ast.ImportFrom):
            continue
        for imported in node.names:
            if imported.name == "JsonValue":
                result.add(imported.asname or imported.name)
    return result


def _contains_json_mapping(
    annotation: ast.AST,
    mapping_names: set[str],
    json_value_names: set[str],
    annotated_names: set[str] | None = None,
) -> bool:
    type_nodes = _annotation_type_nodes(annotation, annotated_names or {"Annotated"})
    return any(
        isinstance(child, ast.Subscript)
        and ast.unparse(child.value).split(".")[-1] in mapping_names
        and any(
            (isinstance(value, ast.Name) and value.id in json_value_names)
            or (isinstance(value, ast.Attribute) and value.attr == "JsonValue")
            for value in _annotation_type_nodes(child.slice, annotated_names or {"Annotated"})
        )
        for child in type_nodes
    )


def _json_mapping_contracts(tree: ast.Module, relative: str) -> set[str]:
    mapping_names = _imported_type_names(
        tree, {"dict", "Dict", "Mapping", "MutableMapping", "DefaultDict", "OrderedDict"}
    )
    json_value_names = _json_value_names(tree)
    annotated_names = _imported_type_names(tree, {"Annotated"})
    contracts: set[str] = set()
    for node in ast.walk(tree):
        if isinstance(node, (ast.FunctionDef, ast.AsyncFunctionDef)):
            arguments = (
                *node.args.posonlyargs,
                *node.args.args,
                *node.args.kwonlyargs,
            )
            if node.args.vararg is not None:
                arguments += (node.args.vararg,)
            if node.args.kwarg is not None:
                arguments += (node.args.kwarg,)
            for argument in arguments:
                if argument.annotation is not None and _contains_json_mapping(
                    argument.annotation, mapping_names, json_value_names, annotated_names
                ):
                    contracts.add(
                        f"{relative}:{node.name}.{argument.arg}: {ast.unparse(argument.annotation)}"
                    )
            if node.returns is not None and _contains_json_mapping(
                node.returns, mapping_names, json_value_names, annotated_names
            ):
                contracts.add(f"{relative}:{node.name}.return: {ast.unparse(node.returns)}")
        elif (
            isinstance(node, ast.AnnAssign)
            and isinstance(node.target, ast.Name)
            and ast.unparse(node.annotation).split(".")[-1] == "TypeAlias"
            and node.value is not None
            and _contains_json_mapping(node.value, mapping_names, json_value_names, annotated_names)
        ):
            contracts.add(f"{relative}:type-alias:{node.target.id}: {ast.unparse(node.value)}")
    return contracts


def test_opaque_annotation_check_distinguishes_raw_parser_values() -> None:
    examples = {
        "dict[str, object]": True,
        "Mapping[str, list[object]]": True,
        "dict": True,
        "dict[str, JsonValue]": False,
        "list[str]": False,
        "object": False,
    }
    for source, expected in examples.items():
        tree = ast.parse(f"value: {source}")
        annotation = tree.body[0]
        assert isinstance(annotation, ast.AnnAssign)
        collection_names = _imported_type_names(tree, _canonical_collection_names())
        assert _contains_opaque_collection(annotation.annotation, collection_names) is expected

    aliased = ast.parse("from typing import Mapping as Fields\nvalue: Fields[str, object]")
    annotation = aliased.body[1]
    assert isinstance(annotation, ast.AnnAssign)
    collection_names = _imported_type_names(aliased, _canonical_collection_names())
    assert _contains_opaque_collection(annotation.annotation, collection_names)

    aliased_any = ast.parse("from typing import Any as Unknown\nvalue: list[Unknown]")
    annotation = aliased_any.body[1]
    assert isinstance(annotation, ast.AnnAssign)
    any_names = _imported_type_names(aliased_any, {"Any"})
    assert _contains_any_annotation(annotation.annotation, any_names)

    annotated_clean = ast.parse(
        "from typing import Annotated as Meta\n"
        "from collections.abc import Mapping as Fields\n"
        "value: Meta[Fields[Reference, NativeRecord], Field(default_factory=dict)]"
    )
    annotation = annotated_clean.body[2]
    assert isinstance(annotation, ast.AnnAssign)
    collection_names = _imported_type_names(annotated_clean, _canonical_collection_names())
    annotated_names = _imported_type_names(annotated_clean, {"Annotated"})
    assert not _contains_opaque_collection(annotation.annotation, collection_names, annotated_names)

    annotated_opaque = ast.parse(
        "from typing import Annotated as Meta\n"
        "from collections.abc import Mapping as Fields\n"
        "value: Meta[Fields[str, object], Field(default_factory=dict)]"
    )
    annotation = annotated_opaque.body[2]
    assert isinstance(annotation, ast.AnnAssign)
    collection_names = _imported_type_names(annotated_opaque, _canonical_collection_names())
    annotated_names = _imported_type_names(annotated_opaque, {"Annotated"})
    assert _contains_opaque_collection(annotation.annotation, collection_names, annotated_names)

    metadata_mapping = ast.parse(
        "from typing import Annotated\nvalue: Annotated[str, dict[str, JsonValue]]"
    )
    annotation = metadata_mapping.body[1]
    assert isinstance(annotation, ast.AnnAssign)
    mapping_names = _imported_type_names(
        metadata_mapping,
        {"dict", "Dict", "Mapping", "MutableMapping", "DefaultDict", "OrderedDict"},
    )
    json_value_names = _json_value_names(metadata_mapping)
    annotated_names = _imported_type_names(metadata_mapping, {"Annotated"})
    assert not _contains_json_mapping(
        annotation.annotation, mapping_names, json_value_names, annotated_names
    )


def test_connectivity_view_uses_the_authored_contract_owner() -> None:
    assert get_type_hints(_authored, include_extras=True)["contract"] is (
        ElectricalAnalysisContract
    )


def test_external_json_adapters_keep_the_closed_json_value_type() -> None:
    assert get_type_hints(_gh, include_extras=True)["return"] == JsonValue
    assert get_type_hints(parse_api_model, include_extras=True)["value"] == JsonValue
    assert get_type_hints(PlaytestHost.save, include_extras=True)["document"] == JsonValue
    assert (
        _return_annotation(
            "kicad_tooling/hwrepo/netlist_contract_inputs.py",
            "normalize_native_unconnected_nets",
        )
        == "NetlistRawValue"
    )


def test_fixture_repeatability_keys_use_their_finding_record_types() -> None:
    for module, function in (
        ("kicad_tooling/ci_hosted_open_drain_bias.py", "finding_key"),
        ("kicad_tooling/ci_hosted_serial_peer_net_labels.py", "report_signature"),
    ):
        assert "object" not in _return_annotation(module, function)


def test_package_and_script_annotations_do_not_use_any_or_opaque_collections() -> None:
    roots = (SOURCE_ROOT / "kicad_tooling", SOURCE_ROOT / "scripts")
    violations: list[str] = []
    paths = {path for root in roots for path in root.rglob("*.py")}
    paths.add(SOURCE_ROOT / "kicad_tooling/hwrepo/pcb_variant_probe.py.in")
    for path in sorted(paths):
        relative = path.relative_to(SOURCE_ROOT).as_posix()
        tree = ast.parse(path.read_text(encoding="utf-8"), filename=relative)
        collection_names = _imported_type_names(tree, _canonical_collection_names())
        any_names = _imported_type_names(tree, {"Any"})
        annotated_names = _imported_type_names(tree, {"Annotated"})
        for annotation in _annotations(tree):
            rendered = ast.unparse(annotation)
            if _contains_any_annotation(annotation, any_names, annotated_names):
                violations.append(f"{relative}: Any in {rendered}")
            elif _contains_opaque_collection(annotation, collection_names, annotated_names):
                violations.append(f"{relative}: opaque collection in {rendered}")
    assert not violations, "\n".join(violations)


def test_native_pcb_probe_protocols_declare_the_kicad_shape_contracts() -> None:
    relative = "kicad_tooling/hwrepo/native_pcb_probe.py.in"
    tree = ast.parse((SOURCE_ROOT / relative).read_text(encoding="utf-8"), filename=relative)
    declarations: dict[tuple[str, str], str] = {}
    for node in tree.body:
        if not isinstance(node, ast.ClassDef) or not node.name.startswith("Native"):
            continue
        for member in node.body:
            if isinstance(member, ast.FunctionDef):
                arguments = [
                    *member.args.posonlyargs,
                    *member.args.args,
                    *member.args.kwonlyargs,
                ]
                for argument in arguments:
                    if argument.arg != "self" and argument.annotation is not None:
                        declarations[(node.name, f"{member.name}.{argument.arg}")] = ast.unparse(
                            argument.annotation
                        )
                if member.returns is not None:
                    declarations[(node.name, f"{member.name}.return")] = ast.unparse(member.returns)
            elif isinstance(member, ast.AnnAssign) and isinstance(member.target, ast.Name):
                declarations[(node.name, member.target.id)] = ast.unparse(member.annotation)

    expected = {
        ("NativePad", "GetNumber.return"): "str",
        ("NativeZone", "GetFilledPolysList.return"): "NativePolygonSet",
        ("NativePolygonSet", "Collide.shape"): "NativeShape",
        ("NativeShape", "Collide.other"): "NativePoint | NativePolygonSet",
        ("NativePolygonSetFactory", "__call__.source"): "NativeLineChain | NativePolygonSet",
        ("NativePolygonSetFactory", "__call__.return"): "NativePolygonSet",
        ("NativePcbnew", "SHAPE_POLY_SET"): "NativePolygonSetFactory",
    }
    actual = {key: declarations.get(key) for key in expected}
    assert actual == expected


def test_json_mapping_inventory_recognizes_import_aliases_and_type_aliases() -> None:
    source = """
from collections.abc import Mapping as ObjectMap
from pydantic import JsonValue as JSON
from typing import TypeAlias

WireObject: TypeAlias = dict[str, JSON]

def decode(value: ObjectMap[str, JSON]) -> WireObject: ...
"""
    tree = ast.parse(source)
    assert _json_mapping_contracts(tree, "example.py") == {
        "example.py:type-alias:WireObject: dict[str, JSON]",
        "example.py:decode.value: ObjectMap[str, JSON]",
    }


def test_json_object_mapping_contracts_stay_at_named_boundaries() -> None:
    roots = (SOURCE_ROOT / "kicad_tooling", SOURCE_ROOT / "scripts")
    actual: set[str] = set()
    for root in roots:
        for path in sorted(root.rglob("*.py")):
            relative = path.relative_to(SOURCE_ROOT).as_posix()
            tree = ast.parse(path.read_text(encoding="utf-8"), filename=relative)
            actual.update(_json_mapping_contracts(tree, relative))
    template = SOURCE_ROOT / "kicad_tooling/hwrepo/pcb_variant_probe.py.in"
    template_relative = template.relative_to(SOURCE_ROOT).as_posix()
    template_tree = ast.parse(template.read_text(encoding="utf-8"), filename=template_relative)
    actual.update(_json_mapping_contracts(template_tree, template_relative))

    # These interfaces are the CLI JSON view and nested failure-stage projection,
    # strict/native JSON readers, bounded GLB parser, and MCP playtest wire call.
    # Internal domain operations use models.
    expected = {
        "kicad_tooling/hardware.py:_mapping.return: dict[str, JsonValue]",
        "kicad_tooling/hardware.py:format_text.result: Mapping[str, JsonValue]",
        "kicad_tooling/hwrepo/cli_output.py:mapping.return: dict[str, JsonValue] | None",
        "kicad_tooling/hwrepo/cli_output.py:_source_capture_failure_summaries.stage: Mapping[str, JsonValue]",
        "kicad_tooling/hwrepo/cli_output.py:_stage_failure_summaries.stage: Mapping[str, JsonValue]",
        "kicad_tooling/hwrepo/contracts.py:_unique_object.return: dict[str, JsonValue]",
        "kicad_tooling/hwrepo/native_drc_findings.py:_object.return: dict[str, JsonValue]",
        "kicad_tooling/hwrepo/native_erc_report.py:_object.return: dict[str, JsonValue]",
        "kicad_tooling/hwrepo/native_report_parsing.py:_mapping.return: Mapping[str, JsonValue]",
        "kicad_tooling/hwrepo/pcb_variant_probe.py.in:_unique_object.return: dict[str, JsonValue]",
        "kicad_tooling/hwrepo/three_d_glb.py:_object.return: dict[str, JsonValue]",
        "kicad_tooling/hwrepo/three_d_glb.py:_document_and_binary.return: tuple[dict[str, JsonValue], bytes]",
        "kicad_tooling/hwrepo/three_d_glb.py:_accessor_span.document: Mapping[str, JsonValue]",
        "kicad_tooling/hwrepo/three_d_glb.py:_node_matrix.node: Mapping[str, JsonValue]",
        "kicad_tooling/playtest_mcp.py:call.tool_arguments: Mapping[str, JsonValue]",
    }
    assert actual == expected, (
        f"unreviewed JSON-object contracts: {sorted(actual - expected)}; "
        f"removed or changed contracts: {sorted(expected - actual)}"
    )
