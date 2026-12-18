"""Native creepage rule coverage fault and control cases."""

import pytest

from kicad_tooling.hwrepo.pcb_creepage_rule_review import creepage_coverage_issue
from kicad_tooling.hwrepo.pcb_drc_rule_parser import native_constraints, native_rule_declarations

RULE_ID = "pcb.creepage_rule_underconfigured"
pytestmark = [
    pytest.mark.design_lint,
    pytest.mark.pcb_lint,
    pytest.mark.design_lint_rule(rule_id=RULE_ID),
]


def rule(minimum: str = "0.3mm", severity: str = "error", extra: str = "") -> str:
    return f'(version 1) (rule "SYNTHETIC_CREEPAGE" (severity {severity}) (constraint creepage (min {minimum})) {extra})'


def test_creepage_exact_and_stricter_controls() -> None:
    for minimum in ("0.3mm", "0.4mm"):
        assert (
            creepage_coverage_issue(
                "SYNTHETIC_CREEPAGE", 300000, native_constraints(rule(minimum)), frozenset()
            )
            is None
        )


@pytest.mark.parametrize(
    "source",
    [
        "(version 1)",
        rule("0.2mm"),
        rule(severity="warning"),
        rule(severity="ignore"),
        rule(extra="(condition \"A.Type == 'Pad'\")"),
        rule(extra='(layer "F.Cu")'),
        rule() + '(rule "LATER" (constraint creepage (min 0.1mm)))',
        rule("${MIN}mm"),
    ],
)
def test_creepage_missing_or_ambiguous_rule_is_reviewed(source: str) -> None:
    assert creepage_coverage_issue(
        "SYNTHETIC_CREEPAGE", 300000, native_constraints(source), frozenset()
    )


def test_ignored_creepage_does_not_claim_coverage() -> None:
    assert creepage_coverage_issue(
        "SYNTHETIC_CREEPAGE", 300000, native_constraints(rule()), frozenset({"creepage"})
    )


def test_unrelated_rule_order_preserves_creepage() -> None:
    source = rule() + '(rule "OTHER" (constraint clearance (min 0.2mm)))'
    assert (
        creepage_coverage_issue(
            "SYNTHETIC_CREEPAGE", 300000, native_constraints(source), frozenset()
        )
        is None
    )


@pytest.mark.parametrize("constraint", ["", "(constraint clearance (min 0.2mm))"])
def test_duplicate_named_rule_with_different_constraint_is_ambiguous(constraint: str) -> None:
    source = rule() + f'(rule "synthetic_creepage" {constraint})'
    issue = creepage_coverage_issue(
        "SYNTHETIC_CREEPAGE",
        300_000,
        native_constraints(source),
        frozenset(),
        native_rule_declarations(source),
    )
    assert issue is not None and "Multiple native rules" in issue
