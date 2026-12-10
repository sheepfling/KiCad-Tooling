"""Guard source-bound evidence ownership for connector scope findings."""

from __future__ import annotations

import ast
import json
from dataclasses import replace

import pytest

from kicad_tooling.hwrepo.connector_scope_coverage_candidates import (
    connector_scope_singleton_candidates,
)
from kicad_tooling.hwrepo.design_lint_connector_scope_candidate_evidence import (
    ConnectorScopeSingletonCandidate,
    project_connector_scope_singleton_evidence,
)
from tests.design_lint_fixtures.connector_mixed_return import (
    two_usb_one_serial_return_case,
)
from tests.lint_architecture_support import HWREPO, IMPLEMENTATION_MAX_LINES, line_count

pytestmark = [
    pytest.mark.architecture,
    pytest.mark.design_lint,
    pytest.mark.connector_lint,
    pytest.mark.evidence_lint,
]

RULE_ID = "connector.return_supply_scope_singleton"
_EVIDENCE_OWNER = "design_lint_connector_scope_candidate_evidence.py"
_PROJECTOR = f"kicad_tooling/hwrepo/{_EVIDENCE_OWNER}#project_connector_scope_singleton_evidence"


def _candidate() -> ConnectorScopeSingletonCandidate:
    observed, coverage = two_usb_one_serial_return_case(
        common_return=True,
        return_comparison_groups={
            "J1": "usb-returns",
            "J2": "serial-return",
            "J3": "usb-returns",
        },
    )
    (candidate,) = connector_scope_singleton_candidates(observed, coverage)
    assert isinstance(candidate, ConnectorScopeSingletonCandidate)
    return candidate


def test_candidate_retains_netlist_coverage_and_comparison_scopes() -> None:
    candidate = _candidate()
    source = candidate.source_evidence

    assert source.observed is not None
    assert source.coverage.interface_catalog_sha256 == "9" * 64
    assert source.group.function == "ground/return"
    assert tuple(binding.reference for binding in source.scope_bindings) == ("J1", "J2", "J3")
    assert source.isolated_references == ("J2",)
    assert tuple(candidate.evidence) == (
        "comparison_role",
        "comparable_references",
        "isolated_references",
        "scope_evidence",
        "mapped_pin_assignments",
        "interface_catalog_sha256",
        "interface_catalog_path",
        "J1.3",
        "J2.3",
        "J3.3",
    )
    assert candidate.evidence == project_connector_scope_singleton_evidence(source).evidence


def test_source_and_report_projection_reject_stale_or_tampered_records() -> None:
    candidate = _candidate()
    source = candidate.source_evidence
    changed_observed = source.observed.model_copy(update={"nets": {}})
    with pytest.raises(ValueError, match="current source-bound pin evidence"):
        replace(source, observed=changed_observed)

    changed_basis = replace(
        source.scope_bindings[1],
        scope=replace(source.scope_bindings[1].scope, group="usb-returns"),
    )
    with pytest.raises(ValueError, match="current source-bound coverage"):
        replace(
            source,
            scope_bindings=(source.scope_bindings[0], changed_basis, *source.scope_bindings[2:]),
        )

    with pytest.raises(ValueError, match="retained source"):
        replace(
            candidate,
            evidence={**candidate.evidence, "isolated_references": ("J1",)},
        )


def test_candidate_adapter_only_constructs_typed_source_candidates() -> None:
    path = HWREPO / "connector_scope_coverage_candidates.py"
    tree = ast.parse(path.read_text(encoding="utf-8"), filename=path.name)
    function = next(
        node
        for node in tree.body
        if isinstance(node, ast.FunctionDef) and node.name == "connector_scope_singleton_candidates"
    )

    assert line_count(path) < IMPLEMENTATION_MAX_LINES
    assert any(
        isinstance(node, ast.Call)
        and isinstance(node.func, ast.Attribute)
        and node.func.attr == "from_source_evidence"
        for node in ast.walk(function)
    )
    assert not any(
        isinstance(node, ast.Call)
        and isinstance(node.func, ast.Name)
        and node.func.id == "Candidate"
        for node in ast.walk(function)
    )
    assert not any(
        isinstance(node, ast.keyword) and node.arg == "evidence" for node in ast.walk(function)
    )


def test_catalog_keeps_predicate_owner_and_registers_evidence_owner() -> None:
    catalog = json.loads((HWREPO / "design-lint-rules.json").read_text(encoding="utf-8"))
    rule = next(item for item in catalog["rules"] if item["rule_id"] == RULE_ID)
    predicate = (
        "kicad_tooling/hwrepo/connector_scope_coverage_candidates.py#"
        "connector_scope_singleton_candidates"
    )

    assert rule["implementation_owner"] == predicate
    assert predicate in rule["implementation_refs"]
    assert _PROJECTOR in rule["implementation_refs"]
    assert (
        f"kicad_tooling/hwrepo/{_EVIDENCE_OWNER}#ConnectorScopeSingletonCandidate"
        in rule["implementation_refs"]
    )
    assert (
        f"kicad_tooling/hwrepo/{_EVIDENCE_OWNER}#ConnectorScopeSingletonCandidateSource"
        in rule["implementation_refs"]
    )

    owner = HWREPO / _EVIDENCE_OWNER
    owner_tree = ast.parse(owner.read_text(encoding="utf-8"), filename=owner.name)
    assert line_count(owner) < IMPLEMENTATION_MAX_LINES
    assert {node.name for node in owner_tree.body if isinstance(node, ast.ClassDef)} >= {
        "ConnectorScopeBinding",
        "ConnectorScopeSingletonCandidateSource",
        "ConnectorScopeSingletonCandidate",
    }
