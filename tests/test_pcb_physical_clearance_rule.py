"""Native physical_clearance rule coverage fault and control cases."""

import pytest

from kicad_tooling.hwrepo.pcb_drc_rule_parser import native_constraints, native_rule_declarations
from kicad_tooling.hwrepo.pcb_physical_clearance_rule_review import (
    physical_clearance_coverage_issue,
)

RULE_ID = "pcb.physical_clearance_rule_underconfigured"
pytestmark = [
    pytest.mark.design_lint,
    pytest.mark.pcb_lint,
    pytest.mark.design_lint_rule(rule_id=RULE_ID),
]


def rule(minimum: str = "0.3mm", severity: str = "error", extra: str = "") -> str:
    return f'(version 1) (rule "SYNTHETIC_PHYSICAL_CLEARANCE" (severity {severity}) (constraint physical_clearance (min {minimum})) {extra})'


def test_physical_clearance_exact_and_stricter_controls() -> None:
    for minimum in ("0.3mm", "0.4mm"):
        assert (
            physical_clearance_coverage_issue(
                "SYNTHETIC_PHYSICAL_CLEARANCE",
                300000,
                native_constraints(rule(minimum)),
                frozenset(),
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
        rule() + '(rule "LATER" (constraint physical_clearance (min 0.1mm)))',
        rule("${MIN}mm"),
    ],
)
def test_physical_clearance_missing_or_ambiguous_rule_is_reviewed(source: str) -> None:
    assert physical_clearance_coverage_issue(
        "SYNTHETIC_PHYSICAL_CLEARANCE", 300000, native_constraints(source), frozenset()
    )


def test_ignored_physical_clearance_does_not_claim_coverage() -> None:
    assert physical_clearance_coverage_issue(
        "SYNTHETIC_PHYSICAL_CLEARANCE", 300000, native_constraints(rule()), frozenset({"clearance"})
    )


def test_unrelated_rule_order_preserves_physical_clearance() -> None:
    source = rule() + '(rule "OTHER" (constraint clearance (min 0.2mm)))'
    assert (
        physical_clearance_coverage_issue(
            "SYNTHETIC_PHYSICAL_CLEARANCE", 300000, native_constraints(source), frozenset()
        )
        is None
    )


@pytest.mark.parametrize("constraint", ["", "(constraint clearance (min 0.2mm))"])
def test_duplicate_named_rule_with_different_constraint_is_ambiguous(constraint: str) -> None:
    source = rule() + f'(rule "synthetic_physical_clearance" {constraint})'
    issue = physical_clearance_coverage_issue(
        "SYNTHETIC_PHYSICAL_CLEARANCE",
        300_000,
        native_constraints(source),
        frozenset(),
        native_rule_declarations(source),
    )
    assert issue is not None and "Multiple native rules" in issue


def test_native_clearance_limit_is_not_credited_above_clamp() -> None:
    issue = physical_clearance_coverage_issue(
        "SYNTHETIC_PHYSICAL_CLEARANCE", 600_000_000, native_constraints(rule("600mm")), frozenset()
    )
    assert issue is not None and "500 mm" in issue
