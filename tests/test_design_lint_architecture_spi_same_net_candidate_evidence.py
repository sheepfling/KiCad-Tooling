"""Guard typed evidence ownership for SPI same-net findings."""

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

OWNER = "design_lint_spi_same_net_candidate_evidence.py"
PREDICATES = {
    "spi_same_net.py": (
        "spi_data_input_output_same_net_candidates",
        "bus.spi_data_input_output_same_net",
    ),
    "spi_clock_data_same_net.py": (
        "spi_clock_control_data_same_net_candidates",
        "bus.spi_clock_control_data_same_net",
    ),
    "spi_control_same_net.py": (
        "spi_clock_chip_select_same_net_candidates",
        "bus.spi_clock_chip_select_same_net",
    ),
    "spi_shared_data_outputs.py": (
        "spi_data_outputs_share_net_candidates",
        "bus.spi_data_outputs_share_net",
    ),
}

EVIDENCE_CANDIDATES = {
    "bus.spi_data_outputs_share_net": "SpiSharedDataOutputsCandidate",
}


def _tree(filename: str) -> ast.Module:
    path = HWREPO / filename
    return ast.parse(path.read_text(encoding="utf-8"), filename=filename)


def test_spi_same_net_source_owner_has_typed_evidence_and_candidate_variants() -> None:
    owner = HWREPO / OWNER
    tree = _tree(OWNER)
    classes = {node.name for node in tree.body if isinstance(node, ast.ClassDef)}

    assert line_count(owner) < IMPLEMENTATION_MAX_LINES
    assert classes >= {
        "SpiDataRolesSameNetEvidence",
        "SpiClockDataSameNetEvidence",
        "SpiClockSelectSameNetEvidence",
        "SpiSameNetCandidate",
        "SpiSharedDataOutputEndpoint",
        "SpiSharedDataOutputsEvidence",
        "SpiSharedDataOutputsCandidate",
    }


def test_spi_same_net_predicates_delegate_projection_and_catalog_routes_to_owner() -> None:
    rules = {rule.rule_id: rule for rule in rule_catalog().rules}
    for filename, (predicate_name, rule_id) in PREDICATES.items():
        tree = _tree(filename)
        assert any(
            isinstance(node, ast.FunctionDef) and node.name == predicate_name for node in tree.body
        )
        calls = [node for node in ast.walk(tree) if isinstance(node, ast.Call)]

        assert any(
            isinstance(node.func, ast.Attribute) and node.func.attr == "from_source_evidence"
            for node in calls
        ), filename
        assert not any(
            isinstance(node.func, ast.Name) and node.func.id == "Candidate" for node in calls
        ), filename
        assert not any(
            isinstance(node, ast.keyword) and node.arg == "evidence" for node in ast.walk(tree)
        ), filename

        rule = rules[rule_id]
        assert rule.implementation_owner == f"kicad_tooling/hwrepo/{filename}#{predicate_name}"
        candidate_type = EVIDENCE_CANDIDATES.get(rule_id, "SpiSameNetCandidate")
        assert f"kicad_tooling/hwrepo/{OWNER}#{candidate_type}" in rule.implementation_refs
        if rule_id == "bus.spi_data_outputs_share_net":
            assert (
                f"kicad_tooling/hwrepo/{OWNER}#project_spi_shared_data_outputs_evidence"
                in rule.implementation_refs
            )
            assert (
                "kicad_tooling/hwrepo/spi_role_assignments.py#spi_role_assignment_groups"
                in rule.implementation_refs
            )


def test_spi_shared_chip_select_retains_complete_typed_net_assignments() -> None:
    filename = "design_lint_spi_shared_chip_select_candidate_evidence.py"
    path = HWREPO / filename
    tree = _tree(filename)
    classes = {node.name for node in tree.body if isinstance(node, ast.ClassDef)}
    functions = {node.name for node in tree.body if isinstance(node, ast.FunctionDef)}
    rule = {item.rule_id: item for item in rule_catalog().rules}[
        "bus.spi_chip_select_inputs_share_net"
    ]
    references = set(rule.implementation_refs)

    assert line_count(path) < IMPLEMENTATION_MAX_LINES
    assert classes >= {
        "SpiSharedChipSelectEndpoint",
        "SpiSharedChipSelectNetAssignments",
        "SpiSharedChipSelectEvidence",
        "SpiSharedChipSelectCandidate",
    }
    assert "spi_shared_chip_select_net_assignments" in functions
    assert "project_spi_shared_chip_select_evidence" in functions
    for suffix in (
        "SpiSharedChipSelectEndpoint",
        "SpiSharedChipSelectNetAssignments",
        "SpiSharedChipSelectEvidence",
        "SpiSharedChipSelectCandidate",
        "project_spi_shared_chip_select_evidence",
        "spi_shared_chip_select_net_assignments",
    ):
        assert f"kicad_tooling/hwrepo/{filename}#{suffix}" in references
    assert "kicad_tooling/hwrepo/spi_role_assignments.py#spi_role_assignment_groups" in references

    predicate = _tree("spi_shared_chip_select.py")
    calls = [node for node in ast.walk(predicate) if isinstance(node, ast.Call)]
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


def test_spi_role_assignments_use_the_canonical_native_pin_index() -> None:
    tree = _tree("spi_role_assignments.py")
    function = next(
        node
        for node in tree.body
        if isinstance(node, ast.FunctionDef) and node.name == "spi_role_assignment_groups"
    )

    assert any(
        isinstance(node, ast.Call)
        and isinstance(node.func, ast.Name)
        and node.func.id == "netlist_pin_net_index"
        for node in ast.walk(function)
    )
