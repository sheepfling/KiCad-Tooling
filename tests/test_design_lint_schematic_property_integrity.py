"""Synthetic fault, control, and policy tests for schematic property review."""

from __future__ import annotations

import hashlib
from pathlib import Path

import pytest

from kicad_tooling.hwrepo.contract_coach_models import ContractCoachReport
from kicad_tooling.hwrepo.design_lint_catalog import rule_catalog
from kicad_tooling.hwrepo.design_lint_component_coverage import ComponentMapCoverageInputs
from kicad_tooling.hwrepo.design_lint_evaluation_types import DesignLintEvaluationRequest
from kicad_tooling.hwrepo.design_lint_evaluator import evaluate_request
from kicad_tooling.hwrepo.design_lint_finding_models import DesignLintIgnore, DesignLintRuleOverride
from kicad_tooling.hwrepo.design_lint_policy_models import DesignLintPolicy
from kicad_tooling.hwrepo.design_lint_schematic_property_candidates import (
    schematic_duplicate_footprint_property_candidates,
    schematic_duplicate_value_property_candidates,
    schematic_property_integrity_candidates,
)
from kicad_tooling.hwrepo.design_lint_types import Candidate
from kicad_tooling.hwrepo.netlist_contract_models import ComponentContract, NetlistContract
from kicad_tooling.hwrepo.schematic_geometry_source import source_tree_sha256
from kicad_tooling.hwrepo.schematic_property_checks import (
    schematic_duplicate_property_conflicts,
    schematic_duplicate_value_property_conflicts,
)

pytestmark = [
    pytest.mark.design_lint,
    pytest.mark.schematic_lint,
    pytest.mark.evidence_lint,
]

_ROOT = Path(__file__).parents[1]
_FIXTURES = Path("tests/fixtures/design_lint/duplicate-value-property")
_RULE_ID = "schematic.duplicate_value_property_conflict"
_FOOTPRINT_FIXTURES = Path("tests/fixtures/design_lint/duplicate-footprint-property")
_FOOTPRINT_RULE_ID = "schematic.duplicate_footprint_property_conflict"
_NETLIST_SHA256 = "a" * 64


def _candidates(
    name: str,
    *,
    expected_sha256: str | None = None,
    kicad_version: str = "10.0.5",
) -> tuple[Candidate, ...]:
    source_path = (_FIXTURES / f"{name}.kicad_sch").as_posix()
    source_bytes = (_ROOT / source_path).read_bytes()
    digest = hashlib.sha256(source_bytes).hexdigest()
    return schematic_duplicate_value_property_candidates(
        _ROOT,
        source_path,
        _FIXTURES.as_posix(),
        name,
        {source_path: digest if expected_sha256 is None else expected_sha256},
        _NETLIST_SHA256,
        kicad_version,
        rule_catalog(rule_id=_RULE_ID).rules[0].supported_kicad_versions,
        NetlistContract(
            components={
                "U1": ComponentContract(
                    value="Conflicting alternate value",
                    footprint="Synthetic:Probe_Module",
                )
            },
            nets={},
        ),
    )


def _candidate(
    name: str,
    *,
    expected_sha256: str | None = None,
    kicad_version: str = "10.0.5",
) -> Candidate:
    candidates = _candidates(
        name,
        expected_sha256=expected_sha256,
        kicad_version=kicad_version,
    )
    assert len(candidates) == 1
    return candidates[0]


def _footprint_candidates(
    name: str,
    *,
    expected_sha256: str | None = None,
    kicad_version: str = "10.0.5",
) -> tuple[Candidate, ...]:
    source_path = (_FOOTPRINT_FIXTURES / f"{name}.kicad_sch").as_posix()
    source_bytes = (_ROOT / source_path).read_bytes()
    digest = hashlib.sha256(source_bytes).hexdigest()
    return schematic_duplicate_footprint_property_candidates(
        _ROOT,
        source_path,
        _FOOTPRINT_FIXTURES.as_posix(),
        f"footprint-{name}",
        {source_path: digest if expected_sha256 is None else expected_sha256},
        _NETLIST_SHA256,
        kicad_version,
        rule_catalog(rule_id=_FOOTPRINT_RULE_ID).rules[0].supported_kicad_versions,
        NetlistContract(
            components={
                "U1": ComponentContract(
                    value="Synthetic identity probe",
                    footprint="Synthetic:Alternate_Module",
                )
            },
            nets={},
        ),
    )


def _footprint_candidate(
    name: str,
    *,
    expected_sha256: str | None = None,
    kicad_version: str = "10.0.5",
) -> Candidate:
    candidates = _footprint_candidates(
        name,
        expected_sha256=expected_sha256,
        kicad_version=kicad_version,
    )
    assert len(candidates) == 1
    return candidates[0]


def _project_property_candidates(
    fixture_directory: Path,
    name: str,
    *,
    rules: tuple[DesignLintRuleOverride, ...] = (),
) -> tuple[Candidate, ...]:
    source_path = (fixture_directory / f"{name}.kicad_sch").as_posix()
    source_bytes = (_ROOT / source_path).read_bytes()
    return schematic_property_integrity_candidates(
        _ROOT,
        source_path,
        fixture_directory.as_posix(),
        f"footprint-{name}" if fixture_directory == _FOOTPRINT_FIXTURES else name,
        {source_path: hashlib.sha256(source_bytes).hexdigest()},
        _NETLIST_SHA256,
        "10.0.5",
        rules,
        NetlistContract(
            components={
                "U1": ComponentContract(
                    value="Conflicting alternate value",
                    footprint="Synthetic:Alternate_Module",
                )
            },
            nets={},
        ),
    )


def _evaluate(candidate: Candidate, policy: DesignLintPolicy | None = None):
    observed = NetlistContract(components={}, nets={})
    coach = ContractCoachReport(
        status="READY_FOR_REVIEW",
        project_id="synthetic-duplicate-value-property",
        observed=observed,
        netlist_sha256=_NETLIST_SHA256,
    )
    return evaluate_request(
        DesignLintEvaluationRequest(
            project_id="synthetic-duplicate-value-property",
            coach=coach,
            policy=DesignLintPolicy() if policy is None else policy,
            component_map_coverage=ComponentMapCoverageInputs(),
            schematic_property_candidates=(candidate,),
        )
    )


def test_conflicting_duplicate_value_properties_create_source_bound_review() -> None:
    candidate = _candidate("fault")

    assert candidate.rule_id == _RULE_ID
    assert candidate.subject.startswith("U1 (")
    assert candidate.evidence["scan_state"] == ("complete",)
    assert candidate.evidence["value_property_texts"] == (
        "Synthetic identity probe",
        "Conflicting alternate value",
    )
    assert candidate.evidence["native_netlist_value"] == ("Conflicting alternate value",)
    assert candidate.evidence["native_value_matches_last_property"] == ("true",)
    assert candidate.evidence["kicad_version"] == ("10.0.5",)
    assert candidate.evidence["supported_kicad_versions"] == ("10.0.5", "10.0.6")
    assert candidate.evidence["schematic_sha256"] == (
        hashlib.sha256((_ROOT / _FIXTURES / "fault.kicad_sch").read_bytes()).hexdigest(),
    )
    assert candidate.evidence["schematic_tree_sha256"] == (
        source_tree_sha256(
            {(_FIXTURES / "fault.kicad_sch").as_posix(): candidate.evidence["schematic_sha256"][0]}
        ),
    )
    assert candidate.evidence["netlist_sha256"] == (_NETLIST_SHA256,)

    report = _evaluate(candidate)
    assert report.status == "REVIEW"
    finding = next(item for item in report.findings if item.rule_id == _RULE_ID)
    assert finding.disposition == "OPEN"
    assert finding.mode == "review"


def test_duplicate_value_properties_with_identical_text_are_a_valid_control() -> None:
    assert _candidates("control") == ()


def test_stale_source_hash_emits_incomplete_review_instead_of_a_clean_scan() -> None:
    source_path = (_FIXTURES / "fault.kicad_sch").as_posix()
    candidate = _candidate("fault", expected_sha256="0" * 64)

    assert candidate.rule_id == _RULE_ID
    assert candidate.evidence["scan_state"] == ("incomplete",)
    assert candidate.evidence["expected_schematic_sha256"] == ("0" * 64,)
    assert source_path in candidate.evidence["schematic"]
    assert _evaluate(candidate).status == "REVIEW"


def test_unsupported_exact_kicad_version_emits_incomplete_review() -> None:
    candidate = _candidate("fault", kicad_version="10.0.0")

    assert candidate.evidence["scan_state"] == ("incomplete",)
    assert candidate.evidence["kicad_version"] == ("10.0.0",)
    assert candidate.evidence["supported_kicad_versions"] == ("10.0.5", "10.0.6")


def test_review_rule_supports_block_off_and_exact_fingerprint_ignore() -> None:
    candidate = _candidate("fault")
    finding = next(item for item in _evaluate(candidate).findings if item.rule_id == _RULE_ID)

    blocked = _evaluate(
        candidate,
        DesignLintPolicy(
            rules=(
                DesignLintRuleOverride(
                    rule_id=_RULE_ID,
                    mode="block",
                    reason="Conflicting schematic values require resolution",
                ),
            )
        ),
    )
    disabled = _evaluate(
        candidate,
        DesignLintPolicy(
            rules=(
                DesignLintRuleOverride(
                    rule_id=_RULE_ID,
                    mode="off",
                    reason="This project tracks the conflict elsewhere",
                ),
            )
        ),
    )
    ignored = _evaluate(
        candidate,
        DesignLintPolicy(
            ignores=(
                DesignLintIgnore(
                    rule_id=_RULE_ID,
                    fingerprint=finding.fingerprint,
                    reason="The alternate property is intentionally retained for this project",
                ),
            )
        ),
    )

    assert blocked.status == "FAIL"
    assert disabled.status == "PASS"
    assert next(item for item in disabled.findings if item.rule_id == _RULE_ID).disposition == (
        "RULE_OFF"
    )
    assert ignored.status == "PASS"
    assert next(item for item in ignored.findings if item.rule_id == _RULE_ID).disposition == (
        "IGNORED"
    )


def test_conflict_predicate_preserves_property_order_for_native_comparison() -> None:
    fault_path = _ROOT / _FIXTURES / "fault.kicad_sch"
    source = fault_path.read_bytes()
    first = (
        b'(property "Value" "Synthetic identity probe" (at 76.20 68.58 0)\n'
        b"      (effects (font (size 1.27 1.27))))"
    )
    second = (
        b'(property "Value" "Conflicting alternate value" (at 76.20 71.12 0)\n'
        b"      (effects (font (size 1.27 1.27)) hide))"
    )
    assert source.count(first) == 1
    assert source.count(second) == 1
    before, remaining = source.split(first, 1)
    separator, after = remaining.split(second, 1)
    reordered = before + second + separator + first + after

    original = schematic_duplicate_value_property_conflicts(source)
    reversed_order = schematic_duplicate_value_property_conflicts(reordered)
    assert len(original) == len(reversed_order) == 1
    assert original[0].symbol_uuid == reversed_order[0].symbol_uuid
    assert original[0].values == tuple(reversed(reversed_order[0].values))


def test_conflicting_duplicate_footprint_properties_create_source_bound_review() -> None:
    candidate = _footprint_candidate("fault")

    assert candidate.rule_id == _FOOTPRINT_RULE_ID
    assert candidate.subject.startswith("U1 (")
    assert candidate.evidence["scan_state"] == ("complete",)
    assert candidate.evidence["footprint_property_texts"] == (
        "Synthetic:Probe_Module",
        "Synthetic:Alternate_Module",
    )
    assert candidate.evidence["native_netlist_footprint"] == ("Synthetic:Alternate_Module",)
    assert candidate.evidence["native_footprint_matches_last_property"] == ("true",)
    assert candidate.evidence["kicad_version"] == ("10.0.5",)
    assert candidate.evidence["supported_kicad_versions"] == ("10.0.5", "10.0.6")
    assert candidate.evidence["schematic_sha256"] == (
        hashlib.sha256((_ROOT / _FOOTPRINT_FIXTURES / "fault.kicad_sch").read_bytes()).hexdigest(),
    )
    report = _evaluate(candidate)
    assert report.status == "REVIEW"
    finding = next(item for item in report.findings if item.rule_id == _FOOTPRINT_RULE_ID)
    assert finding.disposition == "OPEN"
    assert finding.mode == "review"


def test_identical_duplicate_footprint_properties_are_a_valid_control() -> None:
    assert _footprint_candidates("control") == ()


def test_stale_footprint_source_hash_emits_incomplete_review() -> None:
    source_path = (_FOOTPRINT_FIXTURES / "fault.kicad_sch").as_posix()
    candidate = _footprint_candidate("fault", expected_sha256="0" * 64)

    assert candidate.rule_id == _FOOTPRINT_RULE_ID
    assert candidate.evidence["scan_state"] == ("incomplete",)
    assert candidate.evidence["expected_schematic_sha256"] == ("0" * 64,)
    assert source_path in candidate.evidence["schematic"]
    assert _evaluate(candidate).status == "REVIEW"


def test_unsupported_footprint_source_version_emits_incomplete_review() -> None:
    candidate = _footprint_candidate("fault", kicad_version="10.0.0")

    assert candidate.rule_id == _FOOTPRINT_RULE_ID
    assert candidate.evidence["scan_state"] == ("incomplete",)
    assert candidate.evidence["kicad_version"] == ("10.0.0",)
    assert candidate.evidence["supported_kicad_versions"] == ("10.0.5", "10.0.6")


def test_footprint_review_rule_supports_block_off_and_exact_fingerprint_ignore() -> None:
    candidate = _footprint_candidate("fault")
    finding = next(
        item for item in _evaluate(candidate).findings if item.rule_id == _FOOTPRINT_RULE_ID
    )
    blocked = _evaluate(
        candidate,
        DesignLintPolicy(
            rules=(
                DesignLintRuleOverride(
                    rule_id=_FOOTPRINT_RULE_ID,
                    mode="block",
                    reason="Conflicting schematic footprints require resolution",
                ),
            )
        ),
    )
    disabled = _evaluate(
        candidate,
        DesignLintPolicy(
            rules=(
                DesignLintRuleOverride(
                    rule_id=_FOOTPRINT_RULE_ID,
                    mode="off",
                    reason="This project tracks the conflict elsewhere",
                ),
            )
        ),
    )
    ignored = _evaluate(
        candidate,
        DesignLintPolicy(
            ignores=(
                DesignLintIgnore(
                    rule_id=_FOOTPRINT_RULE_ID,
                    fingerprint=finding.fingerprint,
                    reason="The alternate footprint is intentionally retained",
                ),
            )
        ),
    )

    assert blocked.status == "FAIL"
    assert disabled.status == "PASS"
    assert next(
        item for item in disabled.findings if item.rule_id == _FOOTPRINT_RULE_ID
    ).disposition == ("RULE_OFF")
    assert ignored.status == "PASS"
    assert next(
        item for item in ignored.findings if item.rule_id == _FOOTPRINT_RULE_ID
    ).disposition == ("IGNORED")


def test_footprint_conflict_predicate_preserves_property_order_for_native_comparison() -> None:
    source = (_ROOT / _FOOTPRINT_FIXTURES / "fault.kicad_sch").read_bytes()
    first = (
        b'(property "Footprint" "Synthetic:Probe_Module" (at 76.20 76.20 0)\n'
        b"      (effects (font (size 1.27 1.27)) hide))"
    )
    second = (
        b'(property "Footprint" "Synthetic:Alternate_Module" (at 76.20 78.74 0)\n'
        b"      (effects (font (size 1.27 1.27)) hide))"
    )
    assert source.count(first) == 1
    assert source.count(second) == 1
    before, remaining = source.split(first, 1)
    separator, after = remaining.split(second, 1)
    reordered = before + second + separator + first + after

    original = schematic_duplicate_property_conflicts(source, "Footprint")
    reversed_order = schematic_duplicate_property_conflicts(reordered, "Footprint")
    assert len(original) == len(reversed_order) == 1
    assert original[0].property_name == "Footprint"
    assert original[0].symbol_uuid == reversed_order[0].symbol_uuid
    assert original[0].values == tuple(reversed(reversed_order[0].values))


def test_property_integrity_scan_coordinator_dispatches_the_value_rule() -> None:
    candidates = _project_property_candidates(_FIXTURES, "fault")

    assert len(candidates) == 1
    assert candidates[0].rule_id == _RULE_ID
    assert candidates[0].evidence["value_property_texts"] == (
        "Synthetic identity probe",
        "Conflicting alternate value",
    )


def test_property_integrity_scan_coordinator_honors_footprint_rule_off() -> None:
    candidates = _project_property_candidates(
        _FOOTPRINT_FIXTURES,
        "fault",
        rules=(
            DesignLintRuleOverride(
                rule_id=_FOOTPRINT_RULE_ID,
                mode="off",
                reason="The project tracks this property conflict elsewhere",
            ),
        ),
    )

    assert candidates == ()
