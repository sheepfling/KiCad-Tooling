"""Keep I3C generic-connector lint in focused interface-owned modules."""

from __future__ import annotations

import pytest

from kicad_tooling.hwrepo.design_lint import rule_catalog
from tests.lint_architecture_support import (
    HWREPO,
    IMPLEMENTATION_MAX_LINES,
    line_count,
)

pytestmark = [pytest.mark.design_lint, pytest.mark.interface_lint, pytest.mark.architecture]

_MODULES = (
    "i3c_generic_connector_models.py",
    "i3c_generic_connector_candidates.py",
    "design_lint_i3c_generic_connector_candidate_evidence.py",
    "design_lint_i3c_generic_connector_candidates.py",
)
_OWNER = "kicad_tooling/hwrepo/i3c_generic_connector_candidates.py#generic_i3c_connector_pairs"


@pytest.mark.design_lint_rule(rule_id="bus.i3c_generic_connector_pair_review")
def test_i3c_generic_connector_rule_has_a_focused_implementation_owner() -> None:
    modules = {name: line_count(HWREPO / name) for name in _MODULES}
    oversized = {
        name: lines for name, lines in modules.items() if lines >= IMPLEMENTATION_MAX_LINES
    }
    rule = next(
        item
        for item in rule_catalog().rules
        if item.rule_id == "bus.i3c_generic_connector_pair_review"
    )

    assert not oversized, f"I3C connector-pair modules reached the review limit: {oversized}"
    assert rule.theme == "interfaces"
    assert rule.implementation_owner == _OWNER
    assert _OWNER in rule.implementation_refs
