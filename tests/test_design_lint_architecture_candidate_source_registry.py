"""Require every design-lint candidate to retain and validate typed evidence."""

from __future__ import annotations

import ast
from pathlib import Path

import pytest

from tests.lint_architecture_support import HWREPO

pytestmark = [
    pytest.mark.architecture,
    pytest.mark.design_lint,
    pytest.mark.evidence_lint,
]

_CANDIDATE_BASES = {"Candidate", "PeerReferenceCandidate"}
_ABSTRACT_CANDIDATE_CLASSES = {("peer_reference_candidate_keys.py", "PeerReferenceCandidate")}
_EXPECTED_THEME_CANDIDATES = {
    ("connector_numeric_peer_open_evidence.py", "ConnectorNumericPeerOpenCandidate"),
    ("connector_peer_candidate_evidence.py", "RepeatedConnectorPinCandidate"),
    ("connector_peer_candidate_evidence.py", "ConnectorPeerPinAssignmentCandidate"),
    (
        "connector_return_positive_rail_candidate_evidence.py",
        "ConnectorReturnPositiveRailCandidate",
    ),
    (
        "connector_return_signal_net_candidate_evidence.py",
        "ConnectorReturnProtocolSignalCandidate",
    ),
    ("oscillator_output_path_candidate_evidence.py", "OscillatorOutputPathCandidate"),
    ("design_lint_led_current_candidate_evidence.py", "LedCurrentRangeCandidate"),
    ("pcb_drc_exclusion_review.py", "PcbDrcExclusionCandidate"),
    ("pcb_mechanical_edge_candidate_evidence.py", "PcbMechanicalEdgeClearanceCandidate"),
    ("power_gpio_control_voltage_candidate_evidence.py", "GpioControlVoltageCandidate"),
    (
        "power_open_drain_control_voltage_candidate_evidence.py",
        "OpenDrainControlVoltageCandidate",
    ),
}
_OPAQUE_SOURCE_TYPES = {"Any", "JsonValue", "Mapping", "MutableMapping", "dict", "object"}
_REPORT_CANDIDATE_ADAPTERS = {
    "ConnectorFootprintAllOpenCandidate": "connector_footprint_all_open_report_candidate",
}


def _candidate_classes(root: Path = HWREPO) -> list[tuple[str, ast.ClassDef]]:
    found: list[tuple[str, ast.ClassDef]] = []
    for path in sorted(root.rglob("*.py")):
        module_path = path.relative_to(root).as_posix()
        tree = ast.parse(path.read_text(encoding="utf-8"))
        found.extend(
            (module_path, node)
            for node in tree.body
            if isinstance(node, ast.ClassDef)
            and (module_path, node.name) not in _ABSTRACT_CANDIDATE_CLASSES
            and any(
                isinstance(base, (ast.Name, ast.Attribute))
                and (base.id if isinstance(base, ast.Name) else base.attr) in _CANDIDATE_BASES
                for base in node.bases
            )
        )
    return found


def _candidate_class_names(candidates: list[tuple[str, ast.ClassDef]]) -> set[str]:
    return {candidate.name for _, candidate in candidates}


def test_inventory_includes_theme_owned_candidates_outside_design_lint_prefix() -> None:
    candidates = {(path, candidate.name) for path, candidate in _candidate_classes()}
    assert _EXPECTED_THEME_CANDIDATES <= candidates


def test_inventory_finds_nested_candidate_owners(tmp_path: Path) -> None:
    owner = tmp_path / "components" / "candidates.py"
    owner.parent.mkdir(parents=True)
    owner.write_text("class Candidate:\n    pass\n\nclass NestedOwner(Candidate):\n    pass\n")

    candidates = {(path, candidate.name) for path, candidate in _candidate_classes(tmp_path)}

    assert ("components/candidates.py", "NestedOwner") in candidates


def _method(candidate: ast.ClassDef, name: str) -> ast.FunctionDef | None:
    return next(
        (
            node
            for node in candidate.body
            if isinstance(node, ast.FunctionDef) and node.name == name
        ),
        None,
    )


def _projector_calls(node: ast.AST) -> bool:
    return any(
        isinstance(child, ast.Call)
        and isinstance(child.func, ast.Name)
        and child.func.id.startswith("project_")
        for child in ast.walk(node)
    )


def _calls_named(node: ast.AST, name: str) -> bool:
    return any(
        isinstance(child, ast.Call) and isinstance(child.func, ast.Name) and child.func.id == name
        for child in ast.walk(node)
    )


def test_rule_candidates_retain_typed_source_and_validate_the_wire_projection() -> None:
    candidates = _candidate_classes()
    assert candidates, "the design-lint source inventory should include candidate owners"

    for path, candidate in candidates:
        subject = f"{path}:{candidate.name}"
        source_fields = [
            node
            for node in candidate.body
            if isinstance(node, ast.AnnAssign)
            and isinstance(node.target, ast.Name)
            and node.target.id == "source_evidence"
        ]
        assert len(source_fields) == 1, subject
        source_type = source_fields[0].annotation
        assert isinstance(source_type, ast.Name), subject
        assert source_type.id[:1].isupper(), subject
        assert source_type.id not in _OPAQUE_SOURCE_TYPES, subject

        factory = _method(candidate, "from_source_evidence")
        validator = _method(candidate, "__post_init__")
        assert factory is not None and validator is not None, subject
        assert any(
            isinstance(decorator, ast.Name) and decorator.id == "classmethod"
            for decorator in factory.decorator_list
        ), subject
        factory_args = (*factory.args.args, *factory.args.kwonlyargs)
        assert "source_evidence" in {arg.arg for arg in factory_args}, subject
        adapter = _REPORT_CANDIDATE_ADAPTERS.get(candidate.name)
        if adapter is None:
            assert _projector_calls(factory), subject
            projection_name = "projection"
        else:
            assert _calls_named(factory, adapter), subject
            projection_name = "projected"

        constructors = [
            node
            for node in ast.walk(factory)
            if isinstance(node, ast.Call)
            and isinstance(node.func, ast.Name)
            and node.func.id == "cls"
        ]
        assert len(constructors) == 1, subject
        keywords = {keyword.arg: keyword.value for keyword in constructors[0].keywords}
        source_expression = keywords.get("source_evidence")
        assert isinstance(source_expression, ast.Name), subject
        assert source_expression.id == "source_evidence", subject
        for field in ("rule_id", "evidence"):
            projected = keywords.get(field)
            assert isinstance(projected, ast.Attribute), subject
            assert projected.attr == field, subject
            assert isinstance(projected.value, ast.Name), subject
            assert projected.value.id == projection_name, subject

        if adapter is None:
            assert _projector_calls(validator), subject
        else:
            assert _calls_named(validator, adapter), subject
        assert any(
            isinstance(node, ast.Call)
            and isinstance(node.func, ast.Attribute)
            and node.func.attr == "__post_init__"
            for node in ast.walk(validator)
        ), subject
        assert any(isinstance(node, ast.Raise) for node in ast.walk(validator)), subject


def test_production_candidates_are_constructed_through_the_source_factory() -> None:
    candidates = _candidate_classes()
    candidate_names = _candidate_class_names(candidates)
    assert candidate_names

    violations: list[str] = []
    for path in sorted(HWREPO.parent.rglob("*.py")):
        tree = ast.parse(path.read_text(encoding="utf-8"))
        local_candidate_names = {
            node.name
            for node in tree.body
            if isinstance(node, ast.ClassDef) and node.name in candidate_names
        }
        for node in ast.walk(tree):
            if isinstance(node, ast.ImportFrom):
                local_candidate_names.update(
                    alias.asname or alias.name
                    for alias in node.names
                    if alias.name in candidate_names
                )

        for node in ast.walk(tree):
            if not isinstance(node, ast.Call):
                continue
            if isinstance(node.func, ast.Name) and node.func.id in local_candidate_names:
                violations.append(
                    f"{path}:{node.lineno}: {node.func.id}(...) bypasses source factory"
                )
            elif (
                isinstance(node.func, ast.Attribute)
                and isinstance(node.func.value, ast.Name)
                and node.func.value.id in local_candidate_names
                and node.func.attr != "from_source_evidence"
            ):
                violations.append(
                    f"{path}:{node.lineno}: {node.func.value.id}.{node.func.attr}(...) "
                    "bypasses source factory"
                )

    assert not violations, "\n".join(violations)
