"""Every admitted board-only map must have a reachable candidate owner."""

import ast
import inspect
from collections.abc import Callable
from typing import Any

import pytest

from kicad_tooling.hwrepo.design_lint_board_only_policy import BOARD_RULE_MAPS
from kicad_tooling.hwrepo.design_lint_pcb_rule_collection import collect_pcb_rule_candidates

pytestmark = [pytest.mark.design_lint, pytest.mark.pcb_lint]


def reachable_policy_fields(owner: Callable[..., Any]) -> set[str]:
    pending = [owner]
    visited: set[Callable[..., Any]] = set()
    fields: set[str] = set()
    while pending:
        function = pending.pop()
        if function in visited:
            continue
        visited.add(function)
        tree = ast.parse(inspect.getsource(function))
        for node in ast.walk(tree):
            if isinstance(node, ast.Attribute) and node.attr.startswith("pcb_"):
                fields.add(node.attr)
            if isinstance(node, ast.Name) and node.id.endswith("_candidates"):
                child = function.__globals__.get(node.id)
                if inspect.isfunction(child):
                    pending.append(child)
    return fields


def test_every_admitted_board_map_reaches_a_candidate_owner() -> None:
    assert not BOARD_RULE_MAPS - reachable_policy_fields(collect_pcb_rule_candidates)
