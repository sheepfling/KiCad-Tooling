"""Native DRC evidence must not credit malformed nested clauses."""

import pytest

from kicad_tooling.hwrepo.pcb_drc_rule_coverage import compare_native_rules
from kicad_tooling.hwrepo.pcb_drc_rule_parser import native_constraints, native_rules_with_severity
from tests.test_pcb_drc_coverage import pair_map, rules_text

pytestmark = [pytest.mark.design_lint, pytest.mark.pcb_lint, pytest.mark.evidence_lint]


@pytest.mark.parametrize(
    ("before", "after"),
    [
        ("(min 0.25mm)", "(min 0.25mm (unexpected))"),
        ("(severity error)", "(severity error (unexpected))"),
    ],
)
def test_nested_clause_cannot_establish_strict_coverage(before: str, after: str) -> None:
    source = rules_text().replace(
        '(rule "synthetic-dp-width"', '(rule "synthetic-dp-width" (severity error)', 1
    )
    assert before in source
    source = source.replace(before, after, 1)
    spec = pair_map().model_copy(update={"require_explicit_error": True})
    (entry,) = compare_native_rules(spec, source, frozenset())
    width = next(item for item in entry.constraints if item.constraint == "track_width")
    assert width.status != "COVERED"


def test_nested_severity_is_not_a_direct_declaration() -> None:
    source = '(version 1) (rule "bad" (severity ignore (unexpected)) (constraint track_width (min 0.25mm)))'
    assert not native_rules_with_severity(source, "ignore")
    (constraint,) = native_constraints(source)
    assert constraint.severity is None
    assert constraint.severity_issue is not None


def test_nested_version_is_rejected() -> None:
    with pytest.raises(ValueError, match="version 1"):
        native_constraints('(version 1 (unexpected)) (rule "bad")')


@pytest.mark.parametrize(
    "clause",
    ["(opt)", "(opt 0.3mm (unexpected))", "(opt invalid)", "(opt 0.3mm) (opt 0.4mm)", "()"],
)
def test_invalid_optional_clauses_cannot_hide_behind_matching_bounds(clause: str) -> None:
    source = rules_text().replace("(min 0.25mm)", f"(min 0.25mm) {clause}", 1)
    (entry,) = compare_native_rules(pair_map(), source, frozenset())
    width = next(item for item in entry.constraints if item.constraint == "track_width")
    assert width.status == "UNSUPPORTED"


def test_well_formed_optimum_preserves_bound_coverage() -> None:
    source = rules_text().replace("(min 0.25mm)", "(min 0.25mm) (opt 0.3mm)", 1)
    (entry,) = compare_native_rules(pair_map(), source, frozenset())
    assert entry.status == "COMPLETE"


@pytest.mark.parametrize("header", ["track_width extra", 'track_width ""'])
def test_malformed_constraint_header_cannot_be_credited(header: str) -> None:
    source = rules_text().replace("constraint track_width", f"constraint {header}", 1)
    (entry,) = compare_native_rules(pair_map(), source, frozenset())
    width = next(item for item in entry.constraints if item.constraint == "track_width")
    assert width.status == "UNSUPPORTED"
    assert "Malformed constraint header" in (width.issue or "")
