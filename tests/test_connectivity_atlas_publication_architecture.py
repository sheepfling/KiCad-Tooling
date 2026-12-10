"""Guard connectivity-atlas freshness ownership and staged publication."""

from __future__ import annotations

import ast
from dataclasses import is_dataclass
from pathlib import Path
from typing import get_type_hints

import pytest

from kicad_tooling.hwrepo.connectivity_atlas import ConnectivityAtlasFreshnessEvidence
from kicad_tooling.hwrepo.native_netlist_evidence_models import BoundNativeNetlistEvidence
from kicad_tooling.hwrepo.project_configuration_sources import ProjectConfigurationSources

pytestmark = pytest.mark.architecture

_ROOT = Path(__file__).parents[1]
_SOURCE = _ROOT / "kicad_tooling/hwrepo/connectivity_atlas.py"


def _function(tree: ast.Module, name: str) -> ast.FunctionDef:
    return next(
        node for node in tree.body if isinstance(node, ast.FunctionDef) and node.name == name
    )


def test_connectivity_atlas_captures_freshness_and_stages_report_files() -> None:
    lines = _SOURCE.read_text(encoding="utf-8").splitlines()
    tree = ast.parse("\n".join(lines), filename=_SOURCE.as_posix())
    assert len(lines) < 500

    assert is_dataclass(ConnectivityAtlasFreshnessEvidence)
    assert ConnectivityAtlasFreshnessEvidence.__dataclass_params__.frozen
    fields = get_type_hints(ConnectivityAtlasFreshnessEvidence, include_extras=True)
    assert fields["root"] is Path
    assert fields["configuration_sources"] is ProjectConfigurationSources
    assert fields["native_summary_path"] is Path
    assert fields["native_evidence"] is BoundNativeNetlistEvidence
    assert get_type_hints(ConnectivityAtlasFreshnessEvidence.verify)["return"] is type(None)

    builder = _function(tree, "build_connectivity_atlas")
    calls = {
        node.func.id if isinstance(node.func, ast.Name) else node.func.attr
        for node in ast.walk(builder)
        if isinstance(node, ast.Call) and isinstance(node.func, (ast.Name, ast.Attribute))
    }
    assert {
        "ConnectivityAtlasFreshnessEvidence",
        "staged_source_bound_receipt",
        "write_model",
    } <= calls

    html_targets = [
        node.func.value
        for node in ast.walk(builder)
        if isinstance(node, ast.Call)
        and isinstance(node.func, ast.Attribute)
        and node.func.attr == "write_text"
    ]
    assert len(html_targets) == 1
    assert isinstance(html_targets[0], ast.Name) and html_targets[0].id == "html_path"

    report_writes = [
        node
        for node in ast.walk(builder)
        if isinstance(node, ast.Call)
        and isinstance(node.func, ast.Name)
        and node.func.id == "write_model"
    ]
    assert len(report_writes) == 1
    assert ast.unparse(report_writes[0].args[0]) == (
        "publication.staging_directory / 'connectivity-atlas.json'"
    )
