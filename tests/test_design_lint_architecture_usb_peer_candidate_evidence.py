"""Guard the typed source owner for USB peer-reference candidates."""

from __future__ import annotations

import ast
import json

import pytest

from tests.lint_architecture_support import HWREPO, IMPLEMENTATION_MAX_LINES, line_count

pytestmark = [
    pytest.mark.architecture,
    pytest.mark.design_lint,
    pytest.mark.interface_lint,
    pytest.mark.return_path_lint,
    pytest.mark.evidence_lint,
]


def test_usb_peer_evidence_has_a_focused_owner() -> None:
    owner = HWREPO / "design_lint_usb_peer_candidate_evidence.py"
    adapter = HWREPO / "design_lint_usb_peer_candidates.py"
    tree = ast.parse(owner.read_text(encoding="utf-8"), filename=owner.name)

    assert line_count(owner) < IMPLEMENTATION_MAX_LINES
    assert line_count(adapter) < IMPLEMENTATION_MAX_LINES
    assert any(
        isinstance(node, ast.FunctionDef) and node.name == "project_usb_peer_reference_evidence"
        for node in tree.body
    )
    assert any(
        isinstance(node, ast.ClassDef) and node.name == "UsbPeerReferenceCandidate"
        for node in tree.body
    )
    assert any(
        isinstance(node, ast.FunctionDef)
        and node.name == "project_usb_peer_data_pair_crossing_evidence"
        for node in tree.body
    )
    assert any(
        isinstance(node, ast.ClassDef) and node.name == "UsbPeerDataPairCrossingCandidate"
        for node in tree.body
    )


def test_usb_peer_adapter_routes_through_the_typed_owner() -> None:
    path = HWREPO / "design_lint_usb_peer_candidates.py"
    tree = ast.parse(path.read_text(encoding="utf-8"), filename=path.name)
    function = next(
        node
        for node in tree.body
        if isinstance(node, ast.FunctionDef) and node.name == "usb_peer_reference_candidates"
    )

    assert any(
        isinstance(node, ast.Call)
        and isinstance(node.func, ast.Attribute)
        and isinstance(node.func.value, ast.Name)
        and node.func.value.id == "UsbPeerReferenceCandidate"
        and node.func.attr == "from_source_evidence"
        for node in ast.walk(function)
    )
    assert not any(
        isinstance(node, ast.keyword) and node.arg == "evidence" for node in ast.walk(function)
    )


def test_usb_data_crossing_adapter_routes_through_the_typed_owner() -> None:
    path = HWREPO / "usb_peer_data_crossing.py"
    tree = ast.parse(path.read_text(encoding="utf-8"), filename=path.name)
    function = next(
        node
        for node in tree.body
        if isinstance(node, ast.FunctionDef)
        and node.name == "usb_peer_data_pair_crossing_candidates"
    )

    assert any(
        isinstance(node, ast.Call)
        and isinstance(node.func, ast.Attribute)
        and isinstance(node.func.value, ast.Name)
        and node.func.value.id == "UsbPeerDataPairCrossingCandidate"
        and node.func.attr == "from_source_evidence"
        for node in ast.walk(function)
    )
    assert not any(
        isinstance(node, ast.keyword) and node.arg == "evidence" for node in ast.walk(function)
    )


def test_usb_data_crossing_catalog_lists_typed_evidence_owners() -> None:
    catalog = json.loads((HWREPO / "design-lint-rules.json").read_text(encoding="utf-8"))
    rule = next(
        item for item in catalog["rules"] if item["rule_id"] == "bus.usb_peer_data_pair_crossed"
    )
    owner = "kicad_tooling/hwrepo/usb_peer_data_crossing.py#usb_peer_data_pair_crossing_candidates"
    evidence_owner = "kicad_tooling/hwrepo/design_lint_usb_peer_candidate_evidence.py"

    assert rule["theme"] == "interfaces"
    assert rule["implementation_owner"] == owner
    assert owner in rule["implementation_refs"]
    assert {
        f"{evidence_owner}#UsbPeerDataPairCrossingFindingEvidence",
        f"{evidence_owner}#UsbPeerDataPairCrossingCandidate",
        f"{evidence_owner}#project_usb_peer_data_pair_crossing_evidence",
        f"{evidence_owner}#usb_data_path_map_covers_endpoint_pair",
    } <= set(rule["implementation_refs"])
