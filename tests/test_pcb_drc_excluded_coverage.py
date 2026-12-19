"""Excluded custom DRC violations cannot establish active rule coverage."""

import pytest

from kicad_tooling.hwrepo.pcb_drc_models import (
    PcbDifferentialPairRuleMap,
    PcbDifferentialPairRuleRequirement,
    PcbDrcMaximumRequirement,
)
from kicad_tooling.hwrepo.pcb_drc_rule_coverage import compare_native_rules

pytestmark = [pytest.mark.design_lint, pytest.mark.pcb_lint]


@pytest.mark.parametrize("severity", ["ignore", "exclusion", "warning", "error"])
def test_custom_severity_controls_active_coverage(severity: str) -> None:
    requirement = PcbDifferentialPairRuleMap(
        basis="Synthetic",
        requirements=(
            PcbDifferentialPairRuleRequirement(
                id="pair",
                basis="Synthetic",
                positive_net="DATA_P",
                negative_net="DATA_N",
                pair_selector="DATA_",
                skew=PcbDrcMaximumRequirement(max_nm=100_000),
            ),
        ),
    )
    source = (
        f'(version 1) (rule "skew" (severity {severity}) '
        """(condition "A.inDiffPair('DATA_')") (constraint skew (max 0.1mm)))"""
    )
    (entry,) = compare_native_rules(requirement, source, frozenset())
    assert entry.constraints[0].status == (
        "IGNORED" if severity in {"ignore", "exclusion"} else "COVERED"
    )
    assert entry.status == ("INCOMPLETE" if severity in {"ignore", "exclusion"} else "COMPLETE")
