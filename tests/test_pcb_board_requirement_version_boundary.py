"""Reject unsupported versions for authored board-wide requirements."""

from types import SimpleNamespace

import pytest

from kicad_tooling.hwrepo.design_lint_policy_models import DesignLintPolicy
from kicad_tooling.hwrepo.pcb_board_thickness_review import board_thickness_candidates
from kicad_tooling.hwrepo.pcb_connection_width_minimum_review import (
    connection_width_minimum_candidates,
)
from kicad_tooling.hwrepo.pcb_copper_stack_review import copper_stack_candidates
from kicad_tooling.hwrepo.project_models import ProjectKind

pytestmark = [pytest.mark.design_lint, pytest.mark.pcb_lint]


@pytest.mark.parametrize(
    ("field", "scan"),
    (
        ("pcb_board_thickness_map", board_thickness_candidates),
        ("pcb_connection_width_minimum_map", connection_width_minimum_candidates),
        ("pcb_copper_stack_map", copper_stack_candidates),
    ),
)
def test_authored_board_requirements_reject_unknown_version(tmp_path, field, scan):
    config = SimpleNamespace(kind=ProjectKind.PCB, kicad_version="10.0.99")
    policy = DesignLintPolicy()
    assert scan(tmp_path, config, policy, {}) == ()
    authored = policy.model_copy(update={field: object()})
    with pytest.raises(ValueError, match="do not support KiCad 10.0.99"):
        scan(tmp_path, config, authored, {})
