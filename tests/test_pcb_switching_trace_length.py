"""Reviewed switching trace length limits use uniquely resolved native routes."""

import pytest
from pydantic import ValidationError

from kicad_tooling.hwrepo.design_lint import evaluate
from kicad_tooling.hwrepo.design_lint_policy_models import DesignLintPolicy
from kicad_tooling.hwrepo.pcb_switching_loop_review import pcb_switching_loop_entries
from tests.design_lint_fixtures.pcb_switching_loop import (
    coach,
    coverage,
    routed_mapping,
    routed_snapshot,
)

pytestmark = [pytest.mark.design_lint, pytest.mark.pcb_lint, pytest.mark.return_path_lint]


def _mapping(limit: int):
    spec = routed_mapping()
    requirement = spec.requirements[0]
    edge = type(requirement.route_edges[0]).model_validate(
        {**requirement.route_edges[0].model_dump(), "maximum_trace_length_nm": limit}
    )
    requirement = requirement.model_copy(
        update={"route_edges": (edge, *requirement.route_edges[1:])}
    )
    return spec.model_copy(update={"requirements": (requirement,)})


@pytest.mark.parametrize(("limit", "exceeded"), [(1_000_000, False), (999_999, True)])
def test_trace_limit_compares_native_length(limit: int, exceeded: bool) -> None:
    spec = _mapping(limit)
    entry = pcb_switching_loop_entries(spec, routed_snapshot())[0]
    assert entry.route_edges[0].maximum_trace_length_nm == limit
    assert any("exceeds the reviewed" in issue for issue in entry.issues) == exceeded
    report = evaluate(
        "synthetic-loop",
        coach(),
        DesignLintPolicy(pcb_switching_loop_map=spec),
        pcb_switching_loop_coverage=coverage(spec, routed_snapshot()),
    )
    finding = next(
        item for item in report.findings if item.rule_id == "pcb.switching_loop_geometry"
    )
    assert f"maximum length {limit} nm" in finding.evidence["trace_route_edges"][0]


def test_trace_limit_cannot_apply_to_component_or_unresolved_route() -> None:
    spec = _mapping(10)
    edge = spec.requirements[0].route_edges[1]
    with pytest.raises(ValidationError, match="requires a trace edge"):
        type(edge).model_validate({**edge.model_dump(), "maximum_trace_length_nm": 10})
    entry = pcb_switching_loop_entries(spec, routed_snapshot(disconnected=True))[0]
    assert entry.route_edges[0].status == "INCOMPLETE"
    assert not any("exceeds the reviewed" in issue for issue in entry.issues)


def test_report_cannot_omit_authored_trace_limit() -> None:
    spec = _mapping(1_000_000)
    report = coverage(spec, routed_snapshot())
    entry = report.entries[0]
    edge = entry.route_edges[0].model_copy(update={"maximum_trace_length_nm": None})
    altered = entry.model_copy(update={"route_edges": (edge, *entry.route_edges[1:])})
    report = report.model_copy(update={"entries": (altered,)})
    result = evaluate(
        "synthetic-loop",
        coach(),
        DesignLintPolicy(pcb_switching_loop_map=spec),
        pcb_switching_loop_coverage=report,
    )
    assert result.pcb_switching_loop.status == "BLOCKED"
