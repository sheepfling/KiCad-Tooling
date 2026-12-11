"""Guard the typed source route for USB 2.0 same-net review candidates."""

from __future__ import annotations

import ast

import pytest

from kicad_tooling.hwrepo.design_lint_catalog import rule_catalog
from kicad_tooling.hwrepo.design_lint_usb_data_same_net_candidate_evidence import (
    UsbDataSameNetCandidate,
    UsbDataSameNetFindingEvidence,
    project_usb_data_same_net_evidence,
    usb_data_pin_electrical_type,
)
from tests.lint_architecture_support import HWREPO, IMPLEMENTATION_MAX_LINES, line_count

pytestmark = [
    pytest.mark.design_lint,
    pytest.mark.interface_lint,
    pytest.mark.evidence_lint,
    pytest.mark.architecture,
]

OWNER = "design_lint_usb_data_same_net_candidate_evidence.py"
PREDICATE = "usb_data_same_net_candidates"
RULE_ID = "bus.usb_dp_dm_same_net"


def test_usb_data_same_net_evidence_has_one_theme_owner() -> None:
    owner_path = HWREPO / OWNER
    tree = ast.parse(owner_path.read_text(encoding="utf-8"), filename=OWNER)
    classes = {node.name for node in tree.body if isinstance(node, ast.ClassDef)}
    functions = {node.name for node in tree.body if isinstance(node, ast.FunctionDef)}

    assert line_count(owner_path) < IMPLEMENTATION_MAX_LINES
    assert classes == {"UsbDataSameNetFindingEvidence", "UsbDataSameNetCandidate"}
    assert functions == {
        "project_usb_data_same_net_evidence",
        "usb_data_pin_electrical_type",
    }
    assert UsbDataSameNetFindingEvidence.__module__.endswith(OWNER.removesuffix(".py"))
    assert UsbDataSameNetCandidate.__module__.endswith(OWNER.removesuffix(".py"))
    assert project_usb_data_same_net_evidence.__module__.endswith(OWNER.removesuffix(".py"))
    assert usb_data_pin_electrical_type.__module__.endswith(OWNER.removesuffix(".py"))


def test_usb_data_same_net_predicate_routes_through_typed_source_projection() -> None:
    predicate_path = HWREPO / "usb_data_same_net.py"
    tree = ast.parse(predicate_path.read_text(encoding="utf-8"), filename=str(predicate_path))
    predicate = next(
        node for node in tree.body if isinstance(node, ast.FunctionDef) and node.name == PREDICATE
    )
    calls = tuple(node for node in ast.walk(predicate) if isinstance(node, ast.Call))

    assert any(
        isinstance(node, ast.Name) and node.id == "UsbDataSameNetFindingEvidence"
        for node in ast.walk(predicate)
    )
    assert any(
        isinstance(node.func, ast.Attribute) and node.func.attr == "from_source_evidence"
        for node in calls
    )
    assert not any(
        isinstance(node.func, ast.Name) and node.func.id == "Candidate" for node in calls
    )
    assert not any(
        isinstance(node, ast.keyword) and node.arg == "evidence" for node in ast.walk(predicate)
    )

    rule = next(item for item in rule_catalog().rules if item.rule_id == RULE_ID)
    assert rule.theme == "interfaces"
    assert rule.default_mode == "review"
    assert rule.implementation_owner == f"kicad_tooling/hwrepo/usb_data_same_net.py#{PREDICATE}"
    assert {
        f"kicad_tooling/hwrepo/{OWNER}#UsbDataSameNetFindingEvidence",
        f"kicad_tooling/hwrepo/{OWNER}#UsbDataSameNetCandidate",
        f"kicad_tooling/hwrepo/{OWNER}#project_usb_data_same_net_evidence",
        f"kicad_tooling/hwrepo/{OWNER}#usb_data_pin_electrical_type",
    } <= set(rule.implementation_refs)
