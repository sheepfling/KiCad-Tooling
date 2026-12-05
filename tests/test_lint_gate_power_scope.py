"""Keep power lint scope bound to the connector coverage adapters."""

from __future__ import annotations

from pathlib import Path

import pytest

from kicad_tooling.lint_gate_typecheck import POWER_CONNECTIVITY_TYPECHECK_PATHS
from scripts.lint_gate_scope import read_message_scope

pytestmark = [
    pytest.mark.design_lint,
    pytest.mark.catalog_lint,
    pytest.mark.architecture,
    pytest.mark.rule_gate_integrity,
    pytest.mark.ci_lint,
]


@pytest.mark.power_lint
def test_power_area_typechecks_connector_coverage_adapters() -> None:
    repository = Path(__file__).resolve().parents[1]
    scope = read_message_scope("Lint-Area: power_lint", repository)

    assert set(POWER_CONNECTIVITY_TYPECHECK_PATHS).issubset(scope.typecheck_paths)
