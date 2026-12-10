"""Guard the typed USB-C connector/controller CC evidence owner."""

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

OWNER_PATH = "kicad_tooling/hwrepo/design_lint_usb_c_cc_candidate_evidence.py"
RULE_OWNERS = {
    "bus.usb_c_cc_same_net": (
        "kicad_tooling/hwrepo/usb_c_cc_same_net.py#usb_c_cc_same_net_candidates"
    ),
    "bus.usb_c_cc_controller_same_net": (
        "kicad_tooling/hwrepo/usb_c_cc_controller_same_net.py#"
        "usb_c_cc_controller_same_net_candidates"
    ),
    "bus.usb_c_cc_endpoint_crossed": (
        "kicad_tooling/hwrepo/usb_c_cc_endpoint_pairing.py#crossed_usb_c_cc_endpoint_candidates"
    ),
}
RULE_CANDIDATE_REFS = {
    "bus.usb_c_cc_same_net": f"{OWNER_PATH}#UsbCcSameNetCandidate",
    "bus.usb_c_cc_controller_same_net": f"{OWNER_PATH}#UsbCcSameNetCandidate",
    "bus.usb_c_cc_endpoint_crossed": f"{OWNER_PATH}#UsbCcEndpointCrossedCandidate",
}


def test_cc_rules_reference_one_bounded_protocol_evidence_owner() -> None:
    owner = HWREPO / "design_lint_usb_c_cc_candidate_evidence.py"
    tree = ast.parse(owner.read_text(encoding="utf-8"), filename=owner.name)
    classes = {node.name for node in tree.body if isinstance(node, ast.ClassDef)}
    rules = {rule.rule_id: rule for rule in rule_catalog().rules if rule.rule_id in RULE_OWNERS}

    assert line_count(owner) < IMPLEMENTATION_MAX_LINES
    assert classes >= {
        "UsbCcPinEvidence",
        "UsbCcConnectorSameNetEvidence",
        "UsbCcControllerSameNetEvidence",
        "UsbCcSameNetCandidate",
        "UsbCcEndpointCrossedEvidence",
        "UsbCcEndpointCrossedCandidate",
    }
    assert set(rules) == set(RULE_OWNERS)
    for rule_id, rule in rules.items():
        assert rule.theme == "interfaces"
        assert rule.implementation_owner == RULE_OWNERS[rule_id]
        assert RULE_CANDIDATE_REFS[rule_id] in rule.implementation_refs
        if rule_id == "bus.usb_c_cc_endpoint_crossed":
            assert f"{OWNER_PATH}#UsbCcEndpointCrossedEvidence" in rule.implementation_refs


def test_cc_predicates_delegate_candidate_projection() -> None:
    for module, function_name in (
        ("usb_c_cc_same_net.py", "usb_c_cc_same_net_candidates"),
        ("usb_c_cc_controller_same_net.py", "usb_c_cc_controller_same_net_candidates"),
        ("usb_c_cc_endpoint_pairing.py", "crossed_usb_c_cc_endpoint_candidates"),
    ):
        path = HWREPO / module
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
        ), module
        assert not any(
            isinstance(node.func, ast.Name) and node.func.id == "Candidate" for node in calls
        ), module
        assert not any(
            isinstance(node, ast.keyword) and node.arg == "evidence" for node in ast.walk(function)
        ), module


def test_bus_coordinator_passes_its_observed_digest_to_crossed_cc_candidates() -> None:
    path = HWREPO / "design_lint_bus_candidates.py"
    tree = ast.parse(path.read_text(encoding="utf-8"), filename=path.name)
    function = next(
        node
        for node in tree.body
        if isinstance(node, ast.FunctionDef) and node.name == "bus_candidates"
    )
    call = next(
        node
        for node in ast.walk(function)
        if isinstance(node, ast.Call)
        and isinstance(node.func, ast.Name)
        and node.func.id == "crossed_usb_c_cc_endpoint_candidates"
    )

    assert any(
        keyword.arg == "netlist_sha256"
        and isinstance(keyword.value, ast.Attribute)
        and isinstance(keyword.value.value, ast.Name)
        and keyword.value.value.id == "inputs"
        and keyword.value.attr == "netlist_sha256"
        for keyword in call.keywords
    )
