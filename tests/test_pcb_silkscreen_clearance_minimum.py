"""Rule coverage for project-authored silkscreen clearance minimums."""

from __future__ import annotations

import hashlib
from pathlib import Path

import pytest

from kicad_tooling.hwrepo.design_lint_policy_models import DesignLintPolicy
from kicad_tooling.hwrepo.pcb_drc_rule_parser import native_constraints, native_rule_declarations
from kicad_tooling.hwrepo.pcb_silkscreen_clearance_minimum_models import (
    PcbSilkscreenClearanceMinimumMap,
)
from kicad_tooling.hwrepo.pcb_silkscreen_clearance_minimum_review import (
    RULE_ID,
    silkscreen_clearance_rule_coverage_issue,
)

pytestmark = [
    pytest.mark.design_lint,
    pytest.mark.pcb_lint,
    pytest.mark.design_lint_rule(rule_id=RULE_ID),
]

FIXTURES = Path(__file__).parent / "fixtures/design_lint/pcb-silkscreen-clearance-minimum"
RULE_NAME = "SYNTHETIC_SILK_CLEARANCE"
MINIMUM_NM = 300_000
FIXTURE_SHA256 = {
    "board.kicad_pcb": "c1663ce4f5f1f065ff39dbae74aea2456e26ccd93f56a36c66c858b33a1d5bc9",
    "board.kicad_pro": "a7fbab7f11f4d83230aeb93af349fd886a20c519943067721fee94bcea38b324",
    "fault.kicad_dru": "e29039a18b7fe1ec4283a4ea0262d679ccdeaaa94b466717472a4cbaa7a0080c",
    "boundary.kicad_dru": "f536a27ede26d24df569504bc7d79fb55f9bd3701d386a8a906d41ca3159c892",
    "enforced.kicad_dru": "b87d9b977e31b53c2b496e0db4c651e2641563ca6c50c5ae39657d4d5cc35675",
    "weaker.kicad_dru": "889bcb49c0808e756e137ac96b7b5aa9156cf08052957bbb2a0e4d7e5bcbd0ae",
    "native-boundary.kicad_dru": "cee111cba7bc89be30a74393414cd070803afbbed1bdc5f8f316a35c9bfe8c4a",
}


def _map(minimum_nm: int = MINIMUM_NM) -> PcbSilkscreenClearanceMinimumMap:
    return PcbSilkscreenClearanceMinimumMap(
        basis="Synthetic reviewed silkscreen-to-soldermask minimum",
        rule_name=RULE_NAME,
        minimum_silkscreen_clearance_nm=minimum_nm,
    )


def _rule(
    *,
    minimum: str = "0.3mm",
    severity: str = "error",
    condition: str | None = None,
    layer: str | None = None,
    name: str = RULE_NAME,
) -> str:
    clauses = [f'(rule "{name}"', f"  (severity {severity})"]
    if layer is not None:
        clauses.append(f'  (layer "{layer}")')
    clauses.append(f"  (constraint silk_clearance (min {minimum}))")
    if condition is not None:
        clauses.append(f'  (condition "{condition}")')
    clauses.append(")")
    return "(version 1)\n" + "\n".join(clauses) + "\n"


def test_synthetic_fixture_sources_match_reviewed_hashes() -> None:
    actual = {
        name: hashlib.sha256((FIXTURES / name).read_bytes()).hexdigest() for name in FIXTURE_SHA256
    }

    assert actual == FIXTURE_SHA256
    readme = (FIXTURES / "README.md").read_text(encoding="utf-8")
    assert all(value in readme for value in FIXTURE_SHA256.values())


def test_exact_unconditional_blocking_rule_covers_authored_minimum() -> None:
    constraints = native_constraints(_rule(minimum="0.4mm"))

    assert len(constraints) == 1
    assert constraints[0].name == "silk_clearance"
    assert constraints[0].minimum_nm == 400_000
    assert constraints[0].condition_unconditional
    assert silkscreen_clearance_rule_coverage_issue(RULE_NAME, MINIMUM_NM, constraints) is None


@pytest.mark.parametrize(
    ("source", "expected_issue"),
    (
        ("(version 1)", "The project-named native DRC rule is missing."),
        (_rule(minimum="0.2mm"), "differs from or is weaker"),
        (_rule(severity="warning"), "not a blocking error"),
        (_rule(severity="ignore"), "explicitly ignores"),
        (_rule(condition="A.Type == 'Pad'"), "board-wide but the native rule is conditional"),
        (_rule(layer="F.SilkS"), "board-wide but the native rule is layer-restricted"),
    ),
)
def test_missing_or_limited_rule_does_not_claim_coverage(source: str, expected_issue: str) -> None:
    issue = silkscreen_clearance_rule_coverage_issue(
        RULE_NAME, MINIMUM_NM, native_constraints(source)
    )

    assert issue is not None
    assert expected_issue in issue


def test_duplicate_constraint_and_later_override_are_reviewed() -> None:
    duplicate = _rule().replace(
        "(constraint silk_clearance (min 0.3mm))",
        "(constraint silk_clearance (min 0.3mm))\n  (constraint silk_clearance (min 0.4mm))",
    )
    later = (
        "(version 1)\n"
        + _rule().split("\n", 1)[1]
        + _rule(name="LATER_RULE", minimum="0.2mm").split("\n", 1)[1]
    )

    assert "multiple silk_clearance constraints" in (
        silkscreen_clearance_rule_coverage_issue(
            RULE_NAME, MINIMUM_NM, native_constraints(duplicate)
        )
        or ""
    )
    assert "Later silk_clearance rule(s) may override" in (
        silkscreen_clearance_rule_coverage_issue(RULE_NAME, MINIMUM_NM, native_constraints(later))
        or ""
    )


def test_ignored_core_silk_check_does_not_claim_coverage() -> None:
    issue = silkscreen_clearance_rule_coverage_issue(
        RULE_NAME,
        MINIMUM_NM,
        native_constraints(_rule()),
        frozenset({"silk_over_copper"}),
    )

    assert issue == "The native DRC report records silk_over_copper as ignored."


def test_unresolved_rule_variables_do_not_claim_coverage() -> None:
    issue = silkscreen_clearance_rule_coverage_issue(
        RULE_NAME,
        MINIMUM_NM,
        native_constraints(
            '(version 1)\n(rule "SYNTHETIC_SILK_CLEARANCE" (constraint silk_clearance (min ${SILK_MIN}mm)))'
        ),
    )

    assert issue is not None
    assert "text variable substitution" in issue


def test_requirement_map_declares_positive_floor_and_native_rule() -> None:
    assert _map().rule_name == RULE_NAME
    with pytest.raises(ValueError):
        _map(0)


def test_rule_can_be_reviewed_blocked_turned_off_or_exactly_ignored() -> None:
    from kicad_tooling.hwrepo.design_lint import evaluate
    from kicad_tooling.hwrepo.design_lint_finding_models import (
        DesignLintIgnore,
        DesignLintRuleOverride,
    )
    from kicad_tooling.hwrepo.design_lint_types import Candidate
    from kicad_tooling.hwrepo.models import NetlistContract
    from tests.design_lint_fixtures import coach

    candidate = Candidate(
        rule_id=RULE_ID,
        subject="synthetic-board.kicad_dru#SYNTHETIC_SILK_CLEARANCE",
        message="Synthetic incomplete silk-clearance coverage",
        evidence={"configured_minimum_nm": ("200000",)},
    )
    observed = coach(NetlistContract(components={}, nets={}))
    baseline = evaluate(
        observed.project_id, observed, DesignLintPolicy(), pcb_dru_rule_candidates=(candidate,)
    )
    finding = next(item for item in baseline.findings if item.rule_id == RULE_ID)
    assert finding.mode == "review"
    assert finding.disposition == "OPEN"

    blocked = evaluate(
        observed.project_id,
        observed,
        DesignLintPolicy(
            rules=(
                DesignLintRuleOverride(rule_id=RULE_ID, mode="block", reason="Synthetic policy"),
            )
        ),
        pcb_dru_rule_candidates=(candidate,),
    )
    assert next(item for item in blocked.findings if item.rule_id == RULE_ID).mode == "block"

    off = evaluate(
        observed.project_id,
        observed,
        DesignLintPolicy(
            rules=(DesignLintRuleOverride(rule_id=RULE_ID, mode="off", reason="Synthetic policy"),)
        ),
        pcb_dru_rule_candidates=(candidate,),
    )
    assert next(item for item in off.findings if item.rule_id == RULE_ID).disposition == "RULE_OFF"

    ignored = evaluate(
        observed.project_id,
        observed,
        DesignLintPolicy(
            ignores=(
                DesignLintIgnore(
                    rule_id=RULE_ID,
                    fingerprint=finding.fingerprint,
                    reason="Synthetic exact exception",
                ),
            )
        ),
        pcb_dru_rule_candidates=(candidate,),
    )
    assert (
        next(item for item in ignored.findings if item.rule_id == RULE_ID).disposition == "IGNORED"
    )


def test_unrelated_native_rule_order_does_not_change_clearance_coverage() -> None:
    silk = _rule().split("\n", 1)[1]
    clearance = (
        '(rule "UNRELATED" (severity error) '
        "(constraint clearance (min 0.2mm)) (condition \"A.Type == 'Track'\"))"
    )
    first = native_constraints(f"(version 1)\n{silk}\n{clearance}")
    second = native_constraints(f"(version 1)\n{clearance}\n{silk}")

    assert silkscreen_clearance_rule_coverage_issue(RULE_NAME, MINIMUM_NM, first) is None
    assert silkscreen_clearance_rule_coverage_issue(RULE_NAME, MINIMUM_NM, second) is None


def test_duplicate_rule_identity_without_supported_constraint_is_ambiguous() -> None:
    source = _rule() + f'(rule "{RULE_NAME}" (constraint hole_size (min 0.2mm)))'
    constraints = native_constraints(source)
    declarations = native_rule_declarations(source)
    issue = silkscreen_clearance_rule_coverage_issue(
        RULE_NAME, MINIMUM_NM, constraints, declarations=declarations
    )
    assert issue is not None and "Multiple native rules" in issue
