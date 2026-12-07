"""Architecture boundaries for required board-only PCB references."""

from __future__ import annotations

import pytest

from kicad_tooling.hwrepo import models as shared_models
from kicad_tooling.hwrepo import pcb_required_board_only_reference_models
from kicad_tooling.hwrepo.design_lint import rule_catalog
from tests.lint_architecture_support import HWREPO, IMPLEMENTATION_MAX_LINES, line_count

pytestmark = [pytest.mark.design_lint, pytest.mark.pcb_lint, pytest.mark.architecture]


def test_requirement_models_and_predicate_have_focused_pcb_owners() -> None:
    paths = (
        HWREPO / "pcb_required_board_only_reference_models.py",
        HWREPO / "pcb_required_board_only_reference_checks.py",
        HWREPO / "pcb_required_board_only_hole_checks.py",
        HWREPO / "design_lint_pcb_required_board_only_candidate_evidence.py",
        HWREPO / "design_lint_pcb_required_board_only_reference_candidates.py",
        HWREPO / "design_lint_pcb_required_board_only_reference_report.py",
    )
    assert all(line_count(path) < IMPLEMENTATION_MAX_LINES for path in paths)
    assert not hasattr(shared_models, "PcbRequiredBoardOnlyReferenceMap")
    assert pcb_required_board_only_reference_models.PcbRequiredBoardOnlyReferenceMap.__module__.endswith(
        "pcb_required_board_only_reference_models"
    )
    rule = next(
        item for item in rule_catalog().rules if item.rule_id == "pcb.required_board_only_reference"
    )
    assert (
        "kicad_tooling/hwrepo/pcb_required_board_only_hole_checks.py#"
        "compare_required_board_only_hole_geometry"
    ) in rule.implementation_refs


def test_catalog_points_to_deterministic_rule_owner() -> None:
    rule = next(
        item for item in rule_catalog().rules if item.rule_id == "pcb.required_board_only_reference"
    )
    assert rule.theme == "pcb"
    assert rule.default_mode == "block"
    assert rule.implementation_owner == (
        "kicad_tooling/hwrepo/pcb_required_board_only_reference_checks.py#"
        "compare_required_board_only_references"
    )
    assert rule.implementation_owner in rule.implementation_refs
