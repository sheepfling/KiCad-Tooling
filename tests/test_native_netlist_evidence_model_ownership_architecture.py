"""Keep serialized native-evidence identity in its typed model owner."""

from __future__ import annotations

import ast
import hashlib
from pathlib import Path
from typing import get_type_hints

import pytest

from kicad_tooling.hwrepo import (
    design_lint_report_status_models,
    native_netlist_evidence,
    native_netlist_evidence_models,
)

pytestmark = [pytest.mark.architecture, pytest.mark.evidence_lint]

_ROOT = Path(__file__).parents[1]
_MODEL_PATH = _ROOT / "kicad_tooling/hwrepo/native_netlist_evidence_models.py"


def test_native_netlist_identity_owner_is_small_and_service_free() -> None:
    source = _MODEL_PATH.read_text(encoding="utf-8")
    tree = ast.parse(source, filename=_MODEL_PATH.as_posix())

    assert len(source.splitlines()) < 500
    assert any(
        isinstance(node, ast.ClassDef) and node.name == "NativeNetlistEvidenceIdentity"
        for node in tree.body
    )
    assert any(
        isinstance(node, ast.ClassDef) and node.name == "NativeNetlistCapture" for node in tree.body
    )
    assert any(
        isinstance(node, ast.ClassDef) and node.name == "NativeNetlistObservation"
        for node in tree.body
    )
    assert all(not isinstance(node, (ast.FunctionDef, ast.AsyncFunctionDef)) for node in tree.body)


def test_native_netlist_identity_consumers_import_the_model_owner() -> None:
    package = _ROOT / "kicad_tooling/hwrepo"
    for filename in (
        "native_netlist_evidence.py",
        "design_lint_report_status_models.py",
        "electrical_evidence_contract_checks.py",
    ):
        tree = ast.parse((package / filename).read_text(encoding="utf-8"))
        assert any(
            isinstance(node, ast.ImportFrom)
            and node.module == "native_netlist_evidence_models"
            and any(alias.name == "NativeNetlistEvidenceIdentity" for alias in node.names)
            for node in tree.body
        ), filename
    assert not any(
        isinstance(node, ast.ImportFrom) and node.module == "native_netlist_evidence"
        for node in ast.parse(
            (package / "design_lint_report_status_models.py").read_text(encoding="utf-8")
        ).body
    )
    assert (
        get_type_hints(native_netlist_evidence.capture_native_netlist_evidence)["return"]
        is native_netlist_evidence_models.NativeNetlistEvidenceIdentity
    )
    assert (
        get_type_hints(native_netlist_evidence.capture_native_netlist)["return"]
        is native_netlist_evidence_models.NativeNetlistCapture
    )
    assert (
        get_type_hints(native_netlist_evidence.capture_native_netlist_observation)["return"]
        is native_netlist_evidence_models.NativeNetlistObservation
    )
    assert (
        design_lint_report_status_models.NativeNetlistEvidenceIdentity
        is native_netlist_evidence_models.NativeNetlistEvidenceIdentity
    )


def test_bound_native_netlist_uses_and_rechecks_captured_configuration() -> None:
    source_path = _ROOT / "kicad_tooling/hwrepo/native_netlist_evidence.py"
    tree = ast.parse(source_path.read_text(encoding="utf-8"), filename=source_path.name)
    reader = next(
        node
        for node in tree.body
        if isinstance(node, ast.FunctionDef) and node.name == "read_bound_native_netlist"
    )
    calls = [node for node in ast.walk(reader) if isinstance(node, ast.Call)]
    bindings = [
        node
        for node in calls
        if isinstance(node.func, ast.Name) and node.func.id == "validate_native_summary_binding"
    ]
    freshness = [
        node
        for node in calls
        if isinstance(node.func, ast.Attribute) and node.func.attr == "require_current"
    ]

    assert len(bindings) == 1
    assert len(bindings[0].args) == 4
    catalog_source = bindings[0].args[3]
    assert isinstance(catalog_source, ast.Attribute)
    assert catalog_source.attr == "toolchains_catalog_source"
    assert isinstance(catalog_source.value, ast.Name)
    assert catalog_source.value.id == "configuration_sources"
    assert len(freshness) == 2
    assert all(
        isinstance(call.func, ast.Attribute)
        and isinstance(call.func.value, ast.Name)
        and call.func.value.id == "configuration_sources"
        for call in freshness
    )


def test_native_netlist_capture_retains_one_exact_content_identity(tmp_path: Path) -> None:
    path = tmp_path / "netlist.xml"
    original = (
        b'<export><components><comp ref="R1"><value>1k</value>'
        b"<footprint>Device:R</footprint></comp></components></export>"
    )
    path.write_bytes(original)

    capture = native_netlist_evidence.capture_native_netlist(path)

    assert capture.path == path.resolve()
    assert capture.content == original
    assert capture.sha256 == hashlib.sha256(original).hexdigest()
    assert native_netlist_evidence.native_netlist_capture_matches(capture)
    path.write_bytes(original + b" ")
    assert not native_netlist_evidence.native_netlist_capture_matches(capture)


def test_native_netlist_observation_parses_the_captured_bytes(tmp_path: Path) -> None:
    path = tmp_path / "netlist.xml"
    original = (
        b'<export><components><comp ref="R1"><value>1k</value>'
        b"<footprint>Device:R</footprint></comp></components></export>"
    )
    path.write_bytes(original)
    expected_sha256 = hashlib.sha256(original).hexdigest()

    observation = native_netlist_evidence.capture_native_netlist_observation(
        path,
        expected_sha256=expected_sha256,
    )

    assert observation.capture.content == original
    assert observation.capture.sha256 == expected_sha256
    assert observation.netlist.components
    with pytest.raises(ValueError, match="differs from the artifact captured by its summary"):
        native_netlist_evidence.capture_native_netlist_observation(
            path,
            expected_sha256="f" * 64,
        )


def test_live_saved_and_bound_routes_share_the_observation_owner() -> None:
    package = _ROOT / "kicad_tooling/hwrepo"
    functions = {
        "native_project_validation.py": "validate_project",
        "native_evidence.py": "verify_native",
        "native_netlist_evidence.py": "read_bound_native_netlist",
    }
    for filename, function_name in functions.items():
        tree = ast.parse((package / filename).read_text(encoding="utf-8"))
        function = next(
            node
            for node in tree.body
            if isinstance(node, ast.FunctionDef) and node.name == function_name
        )
        calls = [node for node in ast.walk(function) if isinstance(node, ast.Call)]
        assert any(
            isinstance(call.func, ast.Name) and call.func.id == "capture_native_netlist_observation"
            for call in calls
        ), filename
        assert not any(
            isinstance(call.func, ast.Name) and call.func.id == "read_netlist_bytes"
            for call in calls
        ), filename
