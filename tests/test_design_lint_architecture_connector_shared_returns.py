"""Keep shared-return group analysis separate from per-connector scanning."""

import ast
from pathlib import Path

import pytest

pytestmark = [pytest.mark.architecture, pytest.mark.design_lint, pytest.mark.connector_lint]

ROOT = Path(__file__).resolve().parents[1] / "kicad_tooling/hwrepo"


def test_shared_return_group_owner_is_bounded_and_used() -> None:
    owner = (ROOT / "connector_shared_returns.py").read_text(encoding="utf-8")
    scanner = (ROOT / "connector_return_distribution.py").read_text(encoding="utf-8")
    assert len(owner.splitlines()) < 500
    tree = ast.parse(owner)
    assert any(
        isinstance(node, ast.FunctionDef) and node.name == "shared_returns" for node in tree.body
    )
    assert "from .connector_shared_returns import shared_returns" in scanner
    assert "def _shared_returns(" not in scanner


def test_shared_supply_group_owner_is_bounded_and_used() -> None:
    owner = (ROOT / "connector_shared_supplies.py").read_text(encoding="utf-8")
    scanner = (ROOT / "connector_return_distribution.py").read_text(encoding="utf-8")
    assert len(owner.splitlines()) < 500
    assert any(
        isinstance(node, ast.FunctionDef) and node.name == "shared_supplies"
        for node in ast.parse(owner).body
    )
    assert "from .connector_shared_supplies import shared_supplies" in scanner
