"""RC cutoff decisions retain precision beyond displayed floats."""

import math

import pytest

from kicad_tooling.hwrepo.design_lint import evaluate
from kicad_tooling.hwrepo.models import ContractCoachReport, DesignLintPolicy
from tests.test_rc_filters import rc_filter_map, rc_filter_netlist

pytestmark = [
    pytest.mark.design_lint,
    pytest.mark.component_lint,
    pytest.mark.design_lint_rule(rule_id="filter.rc_corner_mismatch"),
]


@pytest.mark.parametrize(
    ("upper", "expected"),
    (
        (1591.5494309189532, "OUT_OF_RANGE"),
        (math.nextafter(1591.5494309189532, math.inf), "COMPLETE"),
    ),
)
def test_nominal_corner_compares_before_display_rounding(upper: float, expected: str) -> None:
    mapping = rc_filter_map()
    (item,) = mapping.filters
    item = item.model_copy(update={"maximum_target_corner_hz": upper})
    coach = ContractCoachReport(
        status="READY_FOR_REVIEW",
        project_id="synthetic-rc",
        observed=rc_filter_netlist(),
        netlist_sha256="a" * 64,
    )
    report = evaluate(
        "synthetic-rc",
        coach,
        DesignLintPolicy(rc_filter_map=mapping.model_copy(update={"filters": (item,)})),
    )
    (entry,) = report.rc_filter_coverage.entries
    assert entry.status == expected
    assert entry.calculated_corner_hz == 1591.5494309189532
    assert any(f.rule_id == "filter.rc_corner_mismatch" for f in report.findings) == (
        expected == "OUT_OF_RANGE"
    )


def test_rc_filter_calculation_ignores_caller_decimal_settings() -> None:
    from decimal import ROUND_UP, Inexact, localcontext

    from kicad_tooling.hwrepo.rc_filters import scan_rc_filter_map

    mapping = rc_filter_map()
    observed = rc_filter_netlist()
    expected = scan_rc_filter_map(mapping, observed, "a" * 64)
    with localcontext() as context:
        context.prec = 3
        context.rounding = ROUND_UP
        context.traps[Inexact] = True
        assert scan_rc_filter_map(mapping, observed, "a" * 64) == expected
