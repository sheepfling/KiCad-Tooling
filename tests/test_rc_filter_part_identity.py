"""Bind optional exact RC component identities."""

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
    ("reference", "actual", "expected_status"),
    (
        ("R1", "R-001", "COMPLETE"),
        ("C1", "C-001", "COMPLETE"),
        ("R1", "R-002", "INCOMPLETE"),
        ("C1", None, "INCOMPLETE"),
    ),
)
def test_rc_exact_part_identity(reference, actual, expected_status) -> None:
    mapping = rc_filter_map()
    (item,) = mapping.filters
    item = item.model_copy(
        update={
            "expected_resistor_part_id": "R-001",
            "expected_capacitor_part_id": "C-001",
        }
    )
    observed = rc_filter_netlist()
    components = dict(observed.components)
    for ref, part in (("R1", "R-001"), ("C1", "C-001")):
        components[ref] = components[ref].model_copy(
            update={"part_id": actual if ref == reference else part}
        )
    observed = observed.model_copy(update={"components": components})
    coach = ContractCoachReport(
        status="READY_FOR_REVIEW",
        project_id="synthetic-rc",
        observed=observed,
        netlist_sha256="a" * 64,
    )
    report = evaluate(
        "synthetic-rc",
        coach,
        DesignLintPolicy(rc_filter_map=mapping.model_copy(update={"filters": (item,)})),
    )
    (entry,) = report.rc_filter_coverage.entries
    assert entry.status == expected_status
    if expected_status == "INCOMPLETE":
        finding = next(f for f in report.findings if f.rule_id == "filter.rc_corner_mismatch")
        label = "resistor" if reference == "R1" else "capacitor"
        assert finding.evidence[f"observed_{label}_part_id"] == (actual or "unknown",)
