"""Board-only projects retain source-bound native DRC rule reviews."""

from pathlib import Path

import pytest

from kicad_tooling.hwrepo.contracts import read_model, write_model
from kicad_tooling.hwrepo.design_lint_policy_models import DesignLintPolicy
from kicad_tooling.hwrepo.native_project_validation_models import ValidationSummary
from kicad_tooling.hwrepo.pcb_creepage_rule_models import PcbCreepageRuleMap
from kicad_tooling.hwrepo.pcb_creepage_rule_review import creepage_rule_candidates
from kicad_tooling.hwrepo.pcb_mechanical_edge_clearance import (
    mechanical_edge_rule_coverage_candidates,
)
from kicad_tooling.hwrepo.pcb_mechanical_edge_models import (
    PcbMechanicalEdgeClearanceMap,
    PcbMechanicalEdgeClearanceRequirement,
)
from kicad_tooling.hwrepo.pcb_physical_clearance_rule_models import PcbPhysicalClearanceRuleMap
from kicad_tooling.hwrepo.pcb_physical_clearance_rule_review import (
    physical_clearance_rule_candidates,
)
from kicad_tooling.hwrepo.pcb_physical_hole_rule_models import PcbPhysicalHoleClearanceRuleMap
from kicad_tooling.hwrepo.pcb_physical_hole_rule_review import (
    physical_hole_clearance_rule_candidates,
)
from kicad_tooling.hwrepo.pcb_silkscreen_clearance_minimum_models import (
    PcbSilkscreenClearanceMinimumMap,
)
from kicad_tooling.hwrepo.pcb_silkscreen_clearance_minimum_review import (
    silkscreen_clearance_minimum_candidates,
)
from kicad_tooling.hwrepo.project_models import ProjectKind
from tests.design_lint_fixtures.pcb_signal_path_source import source_bound_fixture

pytestmark = [pytest.mark.design_lint, pytest.mark.pcb_lint, pytest.mark.evidence_lint]


@pytest.mark.parametrize("theme", ("creepage", "physical", "hole", "silk", "mechanical"))
def test_native_rule_review_applies_to_board_only(tmp_path: Path, theme: str) -> None:
    config, hashes, native, *_ = source_bound_fixture(tmp_path)
    config = config.model_copy(update={"kind": ProjectKind.PCB_ONLY})
    summary_path = native / "summary.json"
    summary = read_model(summary_path, ValidationSummary)
    write_model(summary_path, summary.model_copy(update={"project_kind": ProjectKind.PCB_ONLY}))
    common = {"basis": "Synthetic reviewed DRC", "rule_name": "SYNTHETIC_MISSING"}
    if theme == "creepage":
        policy = DesignLintPolicy(
            pcb_creepage_rule_map=PcbCreepageRuleMap(**common, minimum_creepage_nm=300_000)
        )
        scan = creepage_rule_candidates
    elif theme == "physical":
        policy = DesignLintPolicy(
            pcb_physical_clearance_rule_map=PcbPhysicalClearanceRuleMap(
                **common, minimum_clearance_nm=300_000
            )
        )
        scan = physical_clearance_rule_candidates
    elif theme == "hole":
        policy = DesignLintPolicy(
            pcb_physical_hole_clearance_rule_map=PcbPhysicalHoleClearanceRuleMap(
                **common, minimum_clearance_nm=300_000
            )
        )
        scan = physical_hole_clearance_rule_candidates
    elif theme == "silk":
        policy = DesignLintPolicy(
            pcb_silkscreen_clearance_minimum_map=PcbSilkscreenClearanceMinimumMap(
                **common, minimum_silkscreen_clearance_nm=300_000
            )
        )
        scan = silkscreen_clearance_minimum_candidates
    else:
        policy = DesignLintPolicy(
            pcb_mechanical_edge_clearance_map=PcbMechanicalEdgeClearanceMap(
                basis="Synthetic mechanical review",
                requirements=(
                    PcbMechanicalEdgeClearanceRequirement(
                        id="synthetic",
                        basis="Synthetic drawing",
                        courtyard_layer="F.Courtyard",
                        rule_name="SYNTHETIC_MISSING",
                        minimum_clearance_nm=300_000,
                    ),
                ),
            )
        )
        scan = mechanical_edge_rule_coverage_candidates
    assert scan(tmp_path, config, policy, hashes, native)
