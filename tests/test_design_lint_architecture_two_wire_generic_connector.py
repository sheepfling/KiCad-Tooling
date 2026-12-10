"""Keep protocol-specific two-wire connector rules small and separately owned."""

from __future__ import annotations

import pytest

from kicad_tooling.hwrepo.design_lint_catalog import rule_catalog
from tests.lint_architecture_support import HWREPO, IMPLEMENTATION_MAX_LINES, line_count

pytestmark = [pytest.mark.design_lint, pytest.mark.interface_lint, pytest.mark.architecture]

I2C_MODULES = (
    "i2c_generic_connector_models.py",
    "i2c_generic_connector_candidates.py",
    "design_lint_i2c_generic_connector_candidate_evidence.py",
    "design_lint_i2c_generic_connector_candidates.py",
)
I3C_MODULES = (
    "i3c_generic_connector_models.py",
    "i3c_generic_connector_candidates.py",
    "design_lint_i3c_generic_connector_candidate_evidence.py",
    "design_lint_i3c_generic_connector_candidates.py",
)
SHARED_MODULES = (
    "two_wire_generic_connector_models.py",
    "two_wire_generic_connector_candidates.py",
)


def _assert_rule_modules_are_focused(names: tuple[str, ...], rule_id: str, owner: str) -> None:
    modules = tuple(HWREPO / name for name in (*names, *SHARED_MODULES))
    sizes = {path.name: line_count(path) for path in modules}
    oversized = {name: lines for name, lines in sizes.items() if lines >= IMPLEMENTATION_MAX_LINES}
    rule = next(item for item in rule_catalog().rules if item.rule_id == rule_id)

    assert not oversized, f"{rule_id} modules reached the review limit: {oversized}"
    assert rule.theme == "interfaces"
    assert rule.implementation_owner == owner
    assert owner in rule.implementation_refs


@pytest.mark.design_lint_rule(rule_id="bus.i2c_generic_connector_pair_review")
def test_i2c_generic_connector_rule_uses_focused_protocol_and_shared_modules() -> None:
    _assert_rule_modules_are_focused(
        I2C_MODULES,
        "bus.i2c_generic_connector_pair_review",
        "kicad_tooling/hwrepo/i2c_generic_connector_candidates.py#generic_i2c_connector_pairs",
    )


@pytest.mark.design_lint_rule(rule_id="bus.i3c_generic_connector_pair_review")
def test_i3c_generic_connector_rule_uses_focused_protocol_and_shared_modules() -> None:
    _assert_rule_modules_are_focused(
        I3C_MODULES,
        "bus.i3c_generic_connector_pair_review",
        "kicad_tooling/hwrepo/i3c_generic_connector_candidates.py#generic_i3c_connector_pairs",
    )
