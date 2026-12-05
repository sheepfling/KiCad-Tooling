"""Numbered negative supply rail reports for hash-seed probes."""

from __future__ import annotations

from kicad_tooling.hwrepo.design_lint import evaluate
from kicad_tooling.hwrepo.models import DesignLintPolicy
from tests.design_lint_fixtures import coach
from tests.design_lint_fixtures.numbered_power_rails import (
    negative_numbered_power_rail_cases,
)
from tests.json_types import JsonObject


def _report(*, common: bool) -> JsonObject:
    observed = (
        negative_numbered_power_rail_cases()["negative-numbered-power-control"]
        if common
        else negative_numbered_power_rail_cases()["negative-numbered-power-fault"]
    )
    project_id = (
        "synthetic-negative-numbered-rail-control"
        if common
        else ("synthetic-negative-numbered-rail-fault")
    )
    return evaluate(project_id, coach(observed), DesignLintPolicy()).model_dump(mode="json")


def report_cases() -> JsonObject:
    """Build fault/control reports for the signed numbered rail heuristic."""
    return {
        "numbered_negative_power_rail_fault": _report(common=False),
        "numbered_negative_power_rail_control": _report(common=True),
    }
