"""Authored zone checks must not silently pass unsupported KiCad versions."""

from types import SimpleNamespace

import pytest

from kicad_tooling.hwrepo.design_lint_policy_models import DesignLintPolicy
from kicad_tooling.hwrepo.pcb_zone_clearance_review import zone_clearance_candidates
from kicad_tooling.hwrepo.pcb_zone_pad_connection_review import zone_pad_connection_candidates
from kicad_tooling.hwrepo.pcb_zone_priority_review import zone_priority_candidates
from kicad_tooling.hwrepo.pcb_zone_thermal_gap_review import zone_thermal_gap_candidates
from kicad_tooling.hwrepo.pcb_zone_thermal_width_review import zone_thermal_width_candidates
from kicad_tooling.hwrepo.pcb_zone_thickness_review import zone_thickness_candidates
from kicad_tooling.hwrepo.project_models import ProjectKind

pytestmark = [pytest.mark.design_lint, pytest.mark.pcb_lint]


@pytest.mark.parametrize(
    ("field", "scan"),
    (
        ("pcb_zone_clearance_map", zone_clearance_candidates),
        ("pcb_zone_pad_connection_map", zone_pad_connection_candidates),
        ("pcb_zone_priority_map", zone_priority_candidates),
        ("pcb_zone_thermal_gap_map", zone_thermal_gap_candidates),
        ("pcb_zone_thermal_width_map", zone_thermal_width_candidates),
        ("pcb_zone_thickness_map", zone_thickness_candidates),
    ),
)
def test_authored_zone_checks_reject_unknown_version(tmp_path, field, scan):
    config = SimpleNamespace(kind=ProjectKind.PCB, kicad_version="10.0.99")
    policy = DesignLintPolicy()
    assert scan(tmp_path, config, policy, {}) == ()
    authored = policy.model_copy(update={field: object()})
    with pytest.raises(ValueError, match="do not support KiCad 10.0.99"):
        scan(tmp_path, config, authored, {})
