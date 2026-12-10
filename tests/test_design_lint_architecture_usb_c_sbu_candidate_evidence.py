"""Guard the typed USB-C SBU candidate evidence route."""

from __future__ import annotations

import ast

import pytest

from kicad_tooling.hwrepo.design_lint_catalog import rule_catalog
from tests.lint_architecture_support import HWREPO, IMPLEMENTATION_MAX_LINES, line_count

pytestmark = [
    pytest.mark.architecture,
    pytest.mark.design_lint,
    pytest.mark.interface_lint,
    pytest.mark.evidence_lint,
]

_OWNER_PATH = "kicad_tooling/hwrepo/design_lint_usb_c_sbu_candidate_evidence.py"
_RULE_OWNERS = {
    "bus.usb_c_sbu_unconnected_pin": (
        "kicad_tooling/hwrepo/usb_c_sbu_unconnected_pin.py#unconnected_usb_c_sbu_pins",
        "UsbCSbuUnconnectedPinCandidate",
    ),
    "bus.usb_c_sbu_same_net": (
        "kicad_tooling/hwrepo/usb_c_sbu_same_net.py#usb_c_sbu_same_net_candidates",
        "UsbCSbuSameNetCandidate",
    ),
}


def test_sbu_rules_reference_one_bounded_protocol_evidence_owner() -> None:
    owner = HWREPO / "design_lint_usb_c_sbu_candidate_evidence.py"
    tree = ast.parse(owner.read_text(encoding="utf-8"), filename=owner.name)
    classes = {node.name for node in tree.body if isinstance(node, ast.ClassDef)}
    rules = {rule.rule_id: rule for rule in rule_catalog().rules if rule.rule_id in _RULE_OWNERS}

    assert line_count(owner) < IMPLEMENTATION_MAX_LINES
    assert classes >= {
        "UnconnectedUsbCSbuPin",
        "UsbCSbuPinEvidence",
        "UsbCSbuUnconnectedPinEvidence",
        "UsbCSbuSameNetEvidence",
        "UsbCSbuUnconnectedPinCandidate",
        "UsbCSbuSameNetCandidate",
    }
    assert set(rules) == set(_RULE_OWNERS)
    for rule_id, (implementation_owner, candidate_owner) in _RULE_OWNERS.items():
        rule = rules[rule_id]
        assert rule.theme == "interfaces"
        assert rule.implementation_owner == implementation_owner
        assert implementation_owner in rule.implementation_refs
        assert f"{_OWNER_PATH}#{candidate_owner}" in rule.implementation_refs


@pytest.mark.parametrize(
    ("module_name", "function_name"),
    (
        ("usb_c_sbu_unconnected_pin.py", "usb_c_sbu_unconnected_pin_candidates"),
        ("usb_c_sbu_same_net.py", "usb_c_sbu_same_net_candidates"),
    ),
)
def test_sbu_candidate_adapters_delegate_typed_source_projection(
    module_name: str,
    function_name: str,
) -> None:
    path = HWREPO / module_name
    tree = ast.parse(path.read_text(encoding="utf-8"), filename=path.name)
    function = next(
        node
        for node in tree.body
        if isinstance(node, ast.FunctionDef) and node.name == function_name
    )
    calls = [node for node in ast.walk(function) if isinstance(node, ast.Call)]

    assert any(
        isinstance(node.func, ast.Attribute) and node.func.attr == "from_source_evidence"
        for node in calls
    ), module_name
    assert not any(
        isinstance(node.func, ast.Name) and node.func.id == "Candidate" for node in calls
    ), module_name
    assert not any(
        isinstance(node, ast.keyword) and node.arg == "evidence" for node in ast.walk(function)
    ), module_name
