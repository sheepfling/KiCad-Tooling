"""Explicitly open native contacts cannot establish common connector roles."""

from __future__ import annotations

import pytest

from kicad_tooling.hwrepo.connector_identity import similar_connector_pin_groups
from kicad_tooling.hwrepo.design_lint import evaluate
from kicad_tooling.hwrepo.models import DesignLintPolicy
from tests.design_lint_fixtures import coach, cross_symbol_returns

pytestmark = [
    pytest.mark.design_lint,
    pytest.mark.connector_lint,
    pytest.mark.return_path_lint,
    pytest.mark.design_lint_rule(rule_id="connector.repeated_pin_function"),
]


def test_native_open_return_cannot_appear_common() -> None:
    source = cross_symbol_returns(common=True)
    observed = source.model_copy(update={"unconnected_nets": {"open": ("j2.7",)}})
    groups = similar_connector_pin_groups(observed)
    assert len(groups) == 1
    assert groups[0].pins == {"J1.4": ("GND",), "J2.7": ()}
    report = evaluate("synthetic-open-return", coach(observed), DesignLintPolicy())
    assert any(item.rule_id == "connector.repeated_pin_function" for item in report.findings)


def test_common_native_return_is_control() -> None:
    assert not similar_connector_pin_groups(cross_symbol_returns(common=True))


def test_open_return_order_and_case_are_stable() -> None:
    source = cross_symbol_returns(common=True)
    first = source.model_copy(update={"unconnected_nets": {"open": ("J2.7",)}})
    second = source.model_copy(
        update={
            "unconnected_nets": {"open": ("j2.7",)},
            "nets": dict(reversed(tuple(source.nets.items()))),
        }
    )
    assert similar_connector_pin_groups(first) == similar_connector_pin_groups(second)
