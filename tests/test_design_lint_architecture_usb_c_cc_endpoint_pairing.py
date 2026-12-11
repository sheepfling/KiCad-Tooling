"""Guard the focused owner for USB-C CC endpoint-pairing review."""

from __future__ import annotations

import ast

import pytest

from kicad_tooling.hwrepo.design_lint import rule_catalog
from tests.lint_architecture_support import HWREPO, IMPLEMENTATION_MAX_LINES, line_count

pytestmark = [pytest.mark.design_lint, pytest.mark.interface_lint, pytest.mark.architecture]


def test_crossed_cc_rule_uses_a_small_theme_owned_predicate() -> None:
    owner = "kicad_tooling/hwrepo/usb_c_cc_endpoint_pairing.py#crossed_usb_c_cc_endpoint_candidates"
    rule = next(
        item for item in rule_catalog().rules if item.rule_id == "bus.usb_c_cc_endpoint_crossed"
    )

    assert line_count(HWREPO / "usb_c_cc_endpoint_pairing.py") < IMPLEMENTATION_MAX_LINES
    assert rule.theme == "interfaces"
    assert rule.implementation_owner == owner
    assert owner in rule.implementation_refs


def test_crossed_cc_predicate_uses_a_typed_source_evidence_owner() -> None:
    owner_path = HWREPO / "design_lint_usb_c_cc_endpoint_candidate_evidence.py"
    tree = ast.parse(owner_path.read_text(encoding="utf-8"), filename=owner_path.name)
    classes = {node.name for node in tree.body if isinstance(node, ast.ClassDef)}
    functions = {node.name for node in tree.body if isinstance(node, ast.FunctionDef)}
    predicate_path = HWREPO / "usb_c_cc_endpoint_pairing.py"
    predicate_tree = ast.parse(predicate_path.read_text(encoding="utf-8"))
    predicate = next(
        node
        for node in predicate_tree.body
        if isinstance(node, ast.FunctionDef) and node.name == "crossed_usb_c_cc_endpoint_candidates"
    )
    calls = [node for node in ast.walk(predicate) if isinstance(node, ast.Call)]
    rule = next(
        item for item in rule_catalog().rules if item.rule_id == "bus.usb_c_cc_endpoint_crossed"
    )

    assert line_count(owner_path) < IMPLEMENTATION_MAX_LINES
    assert "UsbCcEndpointEvidence" in classes
    assert "UsbCcCrossedEndpointEvidence" in classes
    assert "UsbCcCrossedEndpointCandidate" in classes
    assert "project_usb_c_cc_crossed_endpoint_evidence" in functions
    assert any(
        isinstance(node.func, ast.Attribute) and node.func.attr == "from_source_evidence"
        for node in calls
    )
    assert not any(
        isinstance(node, ast.keyword) and node.arg == "evidence" for node in ast.walk(predicate)
    )
    assert (
        "kicad_tooling/hwrepo/design_lint_usb_c_cc_endpoint_candidate_evidence.py"
        "#UsbCcCrossedEndpointEvidence"
    ) in rule.implementation_refs
    assert (
        "kicad_tooling/hwrepo/design_lint_usb_c_cc_endpoint_candidate_evidence.py"
        "#UsbCcCrossedEndpointCandidate"
    ) in rule.implementation_refs
    assert (
        "kicad_tooling/hwrepo/design_lint_usb_c_cc_endpoint_candidate_evidence.py"
        "#project_usb_c_cc_crossed_endpoint_evidence"
    ) in rule.implementation_refs
