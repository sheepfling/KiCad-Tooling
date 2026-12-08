"""Keep board-only NPTH edge-rule ownership in its PCB theme module."""

from __future__ import annotations

import pytest

from kicad_tooling.hwrepo.design_lint_catalog import rule_catalog
from kicad_tooling.hwrepo.pcb_required_board_only_hole_edge_clearance import (
    required_board_only_hole_edge_clearance_issue,
)
from tests.lint_architecture_support import HWREPO, IMPLEMENTATION_MAX_LINES, line_count

pytestmark = [pytest.mark.architecture, pytest.mark.design_lint, pytest.mark.pcb_lint]


def test_rule_predicate_has_a_small_theme_owned_module() -> None:
    owner = HWREPO / "pcb_required_board_only_hole_edge_clearance.py"
    collector = HWREPO / "design_lint_pcb_dru_candidates.py"
    rule = next(
        item
        for item in rule_catalog().rules
        if item.rule_id == "pcb.required_board_only_hole_edge_clearance"
    )

    assert line_count(owner) < IMPLEMENTATION_MAX_LINES
    assert line_count(collector) < IMPLEMENTATION_MAX_LINES
    assert required_board_only_hole_edge_clearance_issue.__module__ == (
        "kicad_tooling.hwrepo.pcb_required_board_only_hole_edge_clearance"
    )
    assert rule.implementation_owner == (
        "kicad_tooling/hwrepo/pcb_required_board_only_hole_edge_clearance.py"
        "#required_board_only_hole_edge_clearance_issue"
    )
    assert "pcb_required_board_only_hole_edge_clearance.py" in rule.implementation_owner
    assert "design_lint.py#" not in rule.implementation_owner
    assert "design_lint_pcb_dru_candidates.py#" not in rule.implementation_owner
