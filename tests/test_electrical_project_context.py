"""Behavior checks for named, source-bound electrical project context."""

from __future__ import annotations

from collections.abc import MutableMapping
from pathlib import Path
from typing import cast

import pytest

from kicad_tooling.hwrepo.design_lint_policy_models import DesignLintPolicy
from kicad_tooling.hwrepo.electrical_project_context import (
    ElectricalProjectContext,
    resolve_electrical_project_context,
)
from kicad_tooling.hwrepo.netlist_contract_models import NetlistContract
from tests.synthetic_design_lint_project import synthetic_design_lint_project


def test_resolution_returns_named_contract_and_exact_immutable_sources(tmp_path: Path) -> None:
    root, _ = synthetic_design_lint_project(tmp_path, DesignLintPolicy())

    context = resolve_electrical_project_context(root, "controller")

    assert isinstance(context, ElectricalProjectContext)
    assert context.project_config.project_id == "controller"
    assert isinstance(context.authored_contract, NetlistContract)
    assert set(context.source_hashes) == set(context.project_config.required_inputs)

    caller_owned = dict(context.source_hashes)
    copied = ElectricalProjectContext(
        project_config=context.project_config,
        authored_contract=context.authored_contract,
        source_hashes=caller_owned,
    )
    caller_owned.clear()
    assert copied.source_hashes == context.source_hashes

    source_path, source_digest = next(iter(copied.source_hashes.items()))
    mutable_view = cast(MutableMapping[str, str], copied.source_hashes)
    with pytest.raises(TypeError):
        mutable_view[source_path] = source_digest
