"""Source-bound lint for conflicting duplicate Datasheet and Description fields."""

from __future__ import annotations

import hashlib
from pathlib import Path

import pytest

from kicad_tooling.hwrepo.contract_coach_models import ContractCoachReport
from kicad_tooling.hwrepo.design_lint_component_coverage import ComponentMapCoverageInputs
from kicad_tooling.hwrepo.design_lint_evaluation_types import DesignLintEvaluationRequest
from kicad_tooling.hwrepo.design_lint_evaluator import evaluate_request
from kicad_tooling.hwrepo.design_lint_finding_models import DesignLintIgnore, DesignLintRuleOverride
from kicad_tooling.hwrepo.design_lint_policy_models import DesignLintPolicy
from kicad_tooling.hwrepo.design_lint_schematic_property_candidates import (
    schematic_property_integrity_candidates,
)
from kicad_tooling.hwrepo.design_lint_types import Candidate
from kicad_tooling.hwrepo.netlist_contract_models import NetlistContract
from kicad_tooling.hwrepo.schematic_property_checks import schematic_duplicate_property_conflicts

pytestmark = [
    pytest.mark.design_lint,
    pytest.mark.schematic_lint,
    pytest.mark.evidence_lint,
]

_ROOT = Path(__file__).parents[1]
_FIXTURES = Path("tests/fixtures/design_lint/duplicate-metadata-property")
_NETLIST_SHA256 = "b" * 64
_RULE_IDS = (
    pytest.param(
        "schematic.duplicate_datasheet_property_conflict",
        marks=pytest.mark.design_lint_rule(
            rule_id="schematic.duplicate_datasheet_property_conflict"
        ),
        id="datasheet",
    ),
    pytest.param(
        "schematic.duplicate_description_property_conflict",
        marks=pytest.mark.design_lint_rule(
            rule_id="schematic.duplicate_description_property_conflict"
        ),
        id="description",
    ),
)
_RULE_CASES = (
    pytest.param(
        "schematic.duplicate_datasheet_property_conflict",
        "Datasheet",
        (
            "https://example.invalid/primary.pdf",
            "https://example.invalid/alternate.pdf",
        ),
        marks=pytest.mark.design_lint_rule(
            rule_id="schematic.duplicate_datasheet_property_conflict"
        ),
        id="datasheet",
    ),
    pytest.param(
        "schematic.duplicate_description_property_conflict",
        "Description",
        ("Synthetic metadata probe", "Conflicting alternate description"),
        marks=pytest.mark.design_lint_rule(
            rule_id="schematic.duplicate_description_property_conflict"
        ),
        id="description",
    ),
)


def _candidates(name: str) -> tuple[Candidate, ...]:
    source_path = (_FIXTURES / f"{name}.kicad_sch").as_posix()
    source_hash = hashlib.sha256((_ROOT / source_path).read_bytes()).hexdigest()
    return schematic_property_integrity_candidates(
        _ROOT,
        source_path,
        _FIXTURES.as_posix(),
        name,
        {source_path: source_hash},
        _NETLIST_SHA256,
        "10.0.5",
        (),
        NetlistContract(components={}, nets={}),
    )


def _candidate(name: str, rule_id: str) -> Candidate:
    matches = tuple(item for item in _candidates(name) if item.rule_id == rule_id)
    assert len(matches) == 1
    return matches[0]


def _evaluate(candidate: Candidate, policy: DesignLintPolicy | None = None):
    return evaluate_request(
        DesignLintEvaluationRequest(
            project_id="synthetic-metadata-properties",
            coach=ContractCoachReport(
                status="READY_FOR_REVIEW",
                project_id="synthetic-metadata-properties",
                observed=NetlistContract(components={}, nets={}),
                netlist_sha256=_NETLIST_SHA256,
            ),
            policy=DesignLintPolicy() if policy is None else policy,
            component_map_coverage=ComponentMapCoverageInputs(),
            schematic_property_candidates=(candidate,),
        )
    )


@pytest.mark.parametrize(("rule_id", "property_name", "expected_texts"), _RULE_CASES)
def test_casefolded_metadata_property_name_keeps_conflict_visible(
    rule_id: str, property_name: str, expected_texts: tuple[str, str]
) -> None:
    source = (_ROOT / _FIXTURES / "fault.kicad_sch").read_bytes()

    (conflict,) = schematic_duplicate_property_conflicts(source, property_name)

    assert conflict.property_name == property_name
    assert conflict.values == expected_texts


@pytest.mark.parametrize(("rule_id", "property_name", "expected_texts"), _RULE_CASES)
def test_conflicting_metadata_property_is_source_bound_review(
    rule_id: str,
    property_name: str,
    expected_texts: tuple[str, str],
) -> None:
    candidate = _candidate("fault", rule_id)

    assert candidate.evidence["scan_state"] == ("complete",)
    assert candidate.evidence[f"{property_name.lower()}_property_texts"] == (*expected_texts,)
    assert candidate.evidence["kicad_version"] == ("10.0.5",)
    assert candidate.evidence["netlist_sha256"] == (_NETLIST_SHA256,)
    report = _evaluate(candidate)
    finding = next(item for item in report.findings if item.rule_id == rule_id)
    assert finding.disposition == "OPEN"
    assert finding.mode == "review"
    assert report.status == "REVIEW"


@pytest.mark.parametrize("rule_id", _RULE_IDS)
def test_identical_metadata_property_duplicates_are_quiet(rule_id: str) -> None:
    assert _candidates("control") == ()


@pytest.mark.parametrize("rule_id", _RULE_IDS)
def test_metadata_property_rule_supports_project_policy(rule_id: str) -> None:
    candidate = _candidate("fault", rule_id)
    finding = next(item for item in _evaluate(candidate).findings if item.rule_id == rule_id)
    blocked = _evaluate(
        candidate,
        DesignLintPolicy(
            rules=(
                DesignLintRuleOverride(
                    rule_id=rule_id,
                    mode="block",
                    reason="Conflicting standard metadata needs disposition",
                ),
            )
        ),
    )
    disabled = _evaluate(
        candidate,
        DesignLintPolicy(
            rules=(
                DesignLintRuleOverride(
                    rule_id=rule_id,
                    mode="off",
                    reason="This project tracks metadata elsewhere",
                ),
            )
        ),
    )
    ignored = _evaluate(
        candidate,
        DesignLintPolicy(
            ignores=(
                DesignLintIgnore(
                    rule_id=rule_id,
                    fingerprint=finding.fingerprint,
                    reason="This exact metadata pair is intentionally retained",
                ),
            )
        ),
    )

    assert blocked.status == "FAIL"
    assert disabled.status == "PASS"
    assert ignored.status == "PASS"


@pytest.mark.parametrize("rule_id", _RULE_IDS)
def test_unsupported_version_keeps_metadata_scan_incomplete(rule_id: str) -> None:
    source_path = (_FIXTURES / "fault.kicad_sch").as_posix()
    source_hash = hashlib.sha256((_ROOT / source_path).read_bytes()).hexdigest()
    candidates = schematic_property_integrity_candidates(
        _ROOT,
        source_path,
        _FIXTURES.as_posix(),
        "fault",
        {source_path: source_hash},
        _NETLIST_SHA256,
        "10.0.0",
        (),
        NetlistContract(components={}, nets={}),
    )
    candidate = next(item for item in candidates if item.rule_id == rule_id)

    assert candidate.evidence["scan_state"] == ("incomplete",)
    assert candidate.evidence["kicad_version"] == ("10.0.0",)
