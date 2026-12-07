"""Architecture guard for singleton active component-pin review."""

from __future__ import annotations

from pathlib import Path

import pytest

from kicad_tooling.hwrepo.design_lint import rule_catalog

pytestmark = [pytest.mark.design_lint, pytest.mark.component_lint, pytest.mark.architecture]

RULE_ID = "component.unreviewed_open_named_active_pin"
OWNER = (
    "kicad_tooling/hwrepo/design_lint_components_unreviewed_open_active_pin.py"
    "#unreviewed_open_named_active_pin_candidates"
)


def test_rule_uses_small_component_theme_owner() -> None:
    catalogued = next(item for item in rule_catalog().rules if item.rule_id == RULE_ID)
    assert catalogued.implementation_owner == OWNER
    assert OWNER in catalogued.implementation_refs

    repository = Path(__file__).resolve().parents[1]
    owner_path = repository / OWNER.split("#", maxsplit=1)[0]
    owner_source = owner_path.read_text(encoding="utf-8")
    coordinator_source = (
        repository / "kicad_tooling/hwrepo/design_lint_component_candidates.py"
    ).read_text(encoding="utf-8")
    assert len(owner_source.splitlines()) < 500
    assert "def unreviewed_open_named_active_pin_candidates(" in owner_source
    assert "unreviewed_open_named_active_pin_candidates(" in coordinator_source
    assert "from .design_lint import" not in owner_source
    assert "from .design_lint_candidate_aggregation import" not in owner_source
