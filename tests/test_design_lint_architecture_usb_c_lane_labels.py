"""Guard the USB-C SuperSpeed lane-label rule's focused owner boundary."""

from __future__ import annotations

import ast

import pytest

from kicad_tooling.hwrepo.design_lint import rule_catalog
from tests.lint_architecture_support import (
    HWREPO,
    IMPLEMENTATION_MAX_LINES,
    line_count,
)

pytestmark = [
    pytest.mark.design_lint,
    pytest.mark.interface_lint,
    pytest.mark.evidence_lint,
    pytest.mark.architecture,
]


def test_usb_c_superspeed_lane_label_rule_uses_a_focused_predicate_owner() -> None:
    rule = next(
        item
        for item in rule_catalog().rules
        if item.rule_id == "bus.usb_c_superspeed_lane_label_mismatch"
    )
    owner = HWREPO / "usb_c_superspeed_lane_labels.py"
    evidence_owner = HWREPO / "design_lint_usb_superspeed_lane_label_candidate_evidence.py"
    evidence_filename = evidence_owner.name

    assert rule.theme == "interfaces"
    assert rule.implementation_owner == (
        "kicad_tooling/hwrepo/usb_c_superspeed_lane_labels.py#"
        "usb_c_superspeed_lane_label_mismatch_candidates"
    )
    assert rule.implementation_owner in rule.implementation_refs
    assert (
        "kicad_tooling/hwrepo/bus_signal_pairs.py#usb_c_superspeed_lane_function_role"
        in rule.implementation_refs
    )
    assert (
        "kicad_tooling/hwrepo/bus_signal_pairs.py#usb_ic_superspeed_lane_function_role"
        in rule.implementation_refs
    )
    assert (
        "kicad_tooling/hwrepo/component_references.py#is_integrated_circuit_reference"
        in rule.implementation_refs
    )
    pin_index_ref = "kicad_tooling/hwrepo/netlist_pin_assignments.py#netlist_exact_pin_net_index"
    assert pin_index_ref in rule.implementation_refs
    assert line_count(owner) < IMPLEMENTATION_MAX_LINES
    assert line_count(evidence_owner) < IMPLEMENTATION_MAX_LINES
    assert line_count(HWREPO / "bus_signal_pairs.py") < IMPLEMENTATION_MAX_LINES

    evidence_rule_refs = {
        f"kicad_tooling/hwrepo/{evidence_filename}#{name}"
        for name in (
            "UsbSuperSpeedLaneRole",
            "UsbSuperSpeedLaneLabelEvidence",
            "UsbSuperSpeedLaneLabelCandidate",
            "usb_superspeed_pin_role",
            "usb_superspeed_net_label_role",
            "project_usb_superspeed_lane_label_evidence",
        )
    }
    assert evidence_rule_refs <= set(rule.implementation_refs)

    evidence_tree = ast.parse(evidence_owner.read_text(encoding="utf-8"))
    assert {item.name for item in evidence_tree.body if isinstance(item, ast.ClassDef)} >= {
        "UsbSuperSpeedLaneRole",
        "UsbSuperSpeedLaneLabelEvidence",
        "UsbSuperSpeedLaneLabelCandidate",
    }

    for route_file, index_name in ((owner, "nets_by_pin"), (evidence_owner, "pin_nets")):
        route_tree = ast.parse(route_file.read_text(encoding="utf-8"))
        assert any(
            isinstance(node, ast.ImportFrom)
            and node.module == "netlist_pin_assignments"
            and node.level == 1
            and any(alias.name == "netlist_exact_pin_net_index" for alias in node.names)
            for node in route_tree.body
        )
        assert any(
            isinstance(node, ast.Call)
            and isinstance(node.func, ast.Name)
            and node.func.id == "netlist_exact_pin_net_index"
            for node in ast.walk(route_tree)
        )
        assert any(
            isinstance(node, ast.AnnAssign)
            and isinstance(node.target, ast.Name)
            and node.target.id == index_name
            and isinstance(node.annotation, ast.Name)
            and node.annotation.id == "NetlistExactPinNetIndex"
            for node in ast.walk(route_tree)
        )

    predicate_tree = ast.parse(owner.read_text(encoding="utf-8"))
    predicate_calls = [item for item in ast.walk(predicate_tree) if isinstance(item, ast.Call)]
    assert any(
        isinstance(item.func, ast.Attribute) and item.func.attr == "from_source_evidence"
        for item in predicate_calls
    )
    assert not any(
        isinstance(item.func, ast.Name) and item.func.id == "Candidate" for item in predicate_calls
    )
    assert not any(
        isinstance(item, ast.keyword) and item.arg == "evidence"
        for item in ast.walk(predicate_tree)
    )

    bus_coordinator = ast.parse(
        (HWREPO / "design_lint_bus_candidates.py").read_text(encoding="utf-8")
    )
    calls_digest_bound_route = [
        item
        for item in ast.walk(bus_coordinator)
        if isinstance(item, ast.Call)
        and isinstance(item.func, ast.Name)
        and item.func.id == "usb_c_superspeed_lane_label_mismatch_candidates"
    ]
    assert any(
        any(keyword.arg == "netlist_sha256" for keyword in item.keywords)
        for item in calls_digest_bound_route
    )
