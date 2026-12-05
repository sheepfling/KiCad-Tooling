"""Guard SPI pull-up contract rule ownership and focused module boundaries."""

from __future__ import annotations

import ast

import pytest

from kicad_tooling.hwrepo.design_lint import rule_catalog
from tests.lint_architecture_support import HWREPO, IMPLEMENTATION_MAX_LINES, line_count

pytestmark = [
    pytest.mark.design_lint,
    pytest.mark.interface_lint,
    pytest.mark.architecture,
]

RULE_ID = "bus.spi_chip_select_pullup_contract_coverage"
OWNER = (
    "kicad_tooling/hwrepo/spi_chip_select_pullup_coverage.py#"
    "spi_chip_select_pullup_contract_coverage_candidates"
)


def test_spi_chip_select_pullup_coverage_has_a_theme_owned_predicate() -> None:
    owner = HWREPO / "spi_chip_select_pullup_coverage.py"
    source = ast.parse(owner.read_text(encoding="utf-8"), filename=owner.name)
    rule = next(item for item in rule_catalog().rules if item.rule_id == RULE_ID)

    assert line_count(owner) < IMPLEMENTATION_MAX_LINES
    assert rule.theme == "interfaces"
    assert rule.implementation_owner == OWNER
    assert OWNER in rule.implementation_refs
    assert any(
        isinstance(node, ast.FunctionDef)
        and node.name == "spi_chip_select_pullup_contract_coverage_candidates"
        for node in source.body
    )


def test_spi_pullup_model_owner_and_bus_dispatch_stay_focused() -> None:
    models = HWREPO / "spi_chip_select_bias_models.py"
    coordinator = HWREPO / "design_lint_spi_bus_candidates.py"
    assert line_count(models) < IMPLEMENTATION_MAX_LINES
    assert line_count(coordinator) < IMPLEMENTATION_MAX_LINES
    tree = ast.parse(coordinator.read_text(encoding="utf-8"), filename=coordinator.name)
    assert any(
        isinstance(node, ast.ImportFrom) and node.module == "spi_chip_select_pullup_coverage"
        for node in tree.body
    )
    assert any(
        isinstance(node, ast.Call)
        and isinstance(node.func, ast.Name)
        and node.func.id == "spi_chip_select_pullup_contract_coverage_candidates"
        for node in ast.walk(tree)
    )
