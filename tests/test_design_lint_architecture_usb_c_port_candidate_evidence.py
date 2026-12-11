"""Guard the typed source owner for USB-C port coverage candidates."""

from __future__ import annotations

import ast

import pytest

from kicad_tooling.hwrepo.design_lint import rule_catalog
from kicad_tooling.package_assets import REQUIRED_WHEEL_ASSETS
from tests.lint_architecture_support import HWREPO, IMPLEMENTATION_MAX_LINES, line_count

pytestmark = [
    pytest.mark.architecture,
    pytest.mark.design_lint,
    pytest.mark.interface_lint,
    pytest.mark.evidence_lint,
]


def test_usb_c_port_evidence_has_a_focused_owner() -> None:
    owner = HWREPO / "design_lint_usb_c_port_candidate_evidence.py"
    tree = ast.parse(owner.read_text(encoding="utf-8"), filename=owner.name)

    assert line_count(owner) < IMPLEMENTATION_MAX_LINES
    assert any(
        isinstance(node, ast.FunctionDef) and node.name == "project_usb_c_port_evidence"
        for node in tree.body
    )
    assert any(
        isinstance(node, ast.ClassDef) and node.name == "UsbCPortCandidate" for node in tree.body
    )


def test_usb_c_adapter_routes_through_the_typed_owner() -> None:
    path = HWREPO / "design_lint_usb_c_candidates.py"
    tree = ast.parse(path.read_text(encoding="utf-8"), filename=path.name)
    function = next(
        node
        for node in tree.body
        if isinstance(node, ast.FunctionDef) and node.name == "usb_c_port_candidates"
    )

    assert any(
        isinstance(node, ast.Call)
        and isinstance(node.func, ast.Attribute)
        and isinstance(node.func.value, ast.Name)
        and node.func.value.id == "UsbCPortCandidate"
        and node.func.attr == "from_source_evidence"
        for node in ast.walk(function)
    )
    assert not any(
        isinstance(node, ast.keyword) and node.arg == "evidence" for node in ast.walk(function)
    )


@pytest.mark.design_lint_rule(rule_id="bus.usb_c_vbus_capacitance_review")
def test_vbus_review_candidate_retains_source_and_is_packaged() -> None:
    owner = HWREPO / "design_lint_usb_c_vbus_candidate_evidence.py"
    tree = ast.parse(owner.read_text(encoding="utf-8"), filename=owner.name)
    rule = next(
        item for item in rule_catalog().rules if item.rule_id == "bus.usb_c_vbus_capacitance_review"
    )
    asset = "kicad_tooling/hwrepo/design_lint_usb_c_vbus_candidate_evidence.py"
    expected_references = {
        f"{asset}#UsbCVbusCapacitanceReviewEvidence",
        f"{asset}#project_usb_c_vbus_capacitance_evidence",
    }

    assert line_count(owner) < IMPLEMENTATION_MAX_LINES
    assert any(
        isinstance(node, ast.FunctionDef) and node.name == "validate_current_source"
        for node in ast.walk(tree)
    )
    assert expected_references <= set(rule.implementation_refs)
    assert (
        "tests.test_usb_c_vbus_capacitance_review."
        "test_candidate_retains_vbus_source_and_rejects_projection_after_netlist_mutation"
    ) in rule.metamorphic_fixtures
    assert asset in REQUIRED_WHEEL_ASSETS
