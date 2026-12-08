"""Architecture checks for NC-named pin assignment review."""

from pathlib import Path

import pytest

from kicad_tooling.hwrepo.design_lint import rule_catalog

pytestmark = [
    pytest.mark.design_lint,
    pytest.mark.component_lint,
    pytest.mark.architecture,
    pytest.mark.design_lint_rule(rule_id="component.nc_named_pin_assigned"),
]

RULE_ID = "component.nc_named_pin_assigned"
OWNER = (
    "kicad_tooling/hwrepo/design_lint_component_connected_nc_pin.py"
    "#nc_named_pin_assignment_candidates"
)


def test_rule_has_small_theme_owned_opt_in_implementation() -> None:
    catalogued = next(item for item in rule_catalog().rules if item.rule_id == RULE_ID)
    assert catalogued.theme == "components"
    assert catalogued.default_mode == "off"
    assert catalogued.implementation_owner == OWNER
    assert OWNER in catalogued.implementation_refs

    repository = Path(__file__).resolve().parents[1]
    owner_source = (repository / OWNER.split("#", maxsplit=1)[0]).read_text(encoding="utf-8")
    coordinator_source = (
        repository / "kicad_tooling/hwrepo/design_lint_component_candidates.py"
    ).read_text(encoding="utf-8")
    assert len(owner_source.splitlines()) < 500
    assert "def nc_named_pin_assignment_candidates(" in owner_source
    assert "nc_named_pin_assignment_candidates(" in coordinator_source
    assert "from .design_lint import" not in owner_source
    assert "from .design_lint_candidate_aggregation import" not in owner_source
