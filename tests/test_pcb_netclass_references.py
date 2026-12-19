"""Explicit net-class references must name a declared class."""

import json
from dataclasses import replace
from pathlib import Path
from types import SimpleNamespace
from typing import cast

import pytest

from kicad_tooling.hwrepo.design_lint_pcb_netclass_reference_evidence import (
    NetclassReferenceEvidence,
)
from kicad_tooling.hwrepo.evidence import digest
from kicad_tooling.hwrepo.pcb_netclass_reference_review import undefined_netclass_candidates
from kicad_tooling.hwrepo.pcb_netclass_references import undefined_netclass_references
from kicad_tooling.hwrepo.project_models import ProjectConfig, ProjectKind

pytestmark = [
    pytest.mark.design_lint,
    pytest.mark.pcb_lint,
    pytest.mark.evidence_lint,
    pytest.mark.design_lint_rule(rule_id="pcb.undefined_netclass_reference"),
]


def _document(reverse: bool = False) -> str:
    assignments = {"DATA": ["Fast"], "POWER": ["Missing", "Default"]}
    if reverse:
        assignments = dict(reversed(tuple(assignments.items())))
    return json.dumps(
        {
            "net_settings": {
                "classes": [{"name": "Default"}, {"name": "Fast"}],
                "netclass_assignments": assignments,
                "netclass_patterns": [{"pattern": "USB*", "netclass": "Absent"}],
            }
        }
    )


def test_undefined_explicit_and_pattern_references() -> None:
    references = undefined_netclass_references(_document())
    assert [(item.kind, item.selector, item.netclass) for item in references] == [
        ("assignment", "POWER", "Missing"),
        ("pattern", "USB*", "Absent"),
    ]


def test_defined_and_default_classes_are_controls() -> None:
    document = '{"net_settings":{"classes":[{"name":"Fast"}],"netclass_assignments":{"A":["Fast","Default"]}}}'
    assert not undefined_netclass_references(document)
    assert not undefined_netclass_references("{}")


def test_reference_order_is_stable() -> None:
    assert undefined_netclass_references(_document()) == undefined_netclass_references(
        _document(True)
    )


def test_source_binding_and_candidate_projection(tmp_path: Path) -> None:
    project = tmp_path / "board.kicad_pro"
    project.write_text(_document(), encoding="utf-8")
    config = cast(
        ProjectConfig,
        SimpleNamespace(kind=ProjectKind.PCB, project=project.name, kicad_version="10.0.5"),
    )
    hashes = {project.name: digest(project)}
    candidates = undefined_netclass_candidates(tmp_path, config, hashes)
    assert len(candidates) == 2
    assert candidates[0].evidence["source_sha256"] == (hashes[project.name],)
    with pytest.raises(ValueError, match="source evidence"):
        replace(candidates[0], message="Changed")
    with pytest.raises(ValueError, match="match the source"):
        NetclassReferenceEvidence(
            candidates[0].source_evidence.scan,
            replace(candidates[0].source_evidence.reference, netclass="Forged"),
        )
    assert candidates[0].source_evidence.scan is candidates[1].source_evidence.scan
    project.write_text("{}", encoding="utf-8")
    with pytest.raises(ValueError, match="differ from source-bound"):
        undefined_netclass_candidates(tmp_path, config, hashes)


@pytest.mark.parametrize(
    "document",
    [
        '{"net_settings":{"classes":[{"name":"A"},{"name":"A"}]}}',
        '{"net_settings":{"classes":[],"classes":[]}}',
        '{"net_settings":{"classes":[],"netclass_assignments":{"A":"B"}}}',
    ],
)
def test_invalid_inventory_is_rejected(document: str) -> None:
    with pytest.raises(ValueError):
        undefined_netclass_references(document)
