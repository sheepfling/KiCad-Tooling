"""Keep authored NPTH copper-clearance coverage in focused PCB modules."""

from __future__ import annotations

import pytest

from kicad_tooling.hwrepo.design_lint_catalog import rule_catalog
from kicad_tooling.hwrepo.pcb_required_board_only_hole_copper_clearance import (
    required_board_only_hole_copper_clearance_issue,
)
from tests.lint_architecture_support import HWREPO, IMPLEMENTATION_MAX_LINES, line_count

pytestmark = [pytest.mark.architecture, pytest.mark.design_lint, pytest.mark.pcb_lint]


def test_predicate_and_shared_clearance_service_have_theme_owners() -> None:
    owner = HWREPO / "pcb_required_board_only_hole_copper_clearance.py"
    shared = HWREPO / "pcb_required_board_only_hole_clearance_rule.py"
    collector = HWREPO / "design_lint_pcb_dru_candidates.py"
    rule = next(
        item
        for item in rule_catalog().rules
        if item.rule_id == "pcb.required_board_only_hole_copper_clearance"
    )

    assert all(line_count(path) < IMPLEMENTATION_MAX_LINES for path in (owner, shared, collector))
    assert required_board_only_hole_copper_clearance_issue.__module__ == (
        "kicad_tooling.hwrepo.pcb_required_board_only_hole_copper_clearance"
    )
    assert rule.implementation_owner.endswith(
        "pcb_required_board_only_hole_copper_clearance.py"
        "#required_board_only_hole_copper_clearance_issue"
    )
