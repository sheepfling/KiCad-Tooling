"""Synthetic ERC pin conflict matrix controls and source binding."""

from __future__ import annotations

import json
from pathlib import Path
from types import SimpleNamespace
from typing import cast

import pytest

from kicad_tooling.hwrepo.evidence import digest
from kicad_tooling.hwrepo.project_models import ProjectConfig, ProjectKind
from kicad_tooling.hwrepo.schematic_erc_pin_matrix import (
    core_pin_matrix_relaxation_candidates,
    core_pin_matrix_relaxations,
)

pytestmark = [pytest.mark.design_lint, pytest.mark.schematic_lint, pytest.mark.evidence_lint]


def _matrix() -> list[list[int]]:
    matrix = [[0] * 12 for _ in range(12)]
    for a, b in ((1, 1), (1, 8), (1, 9), (1, 10), (3, 8), (8, 8), (8, 9), (8, 10)):
        matrix[a][b] = matrix[b][a] = 2
    return matrix


def _document(matrix: list[list[int]]) -> str:
    return json.dumps({"erc": {"pin_map": matrix}})


def test_relaxed_core_pairs_preserve_both_directions_and_source(tmp_path: Path) -> None:
    matrix = _matrix()
    matrix[1][8] = 0
    matrix[8][8] = 1
    document = _document(matrix)
    assert core_pin_matrix_relaxations(document) == (
        ("output", "power_out", 0, 2),
        ("power_out", "power_out", 1, 1),
    )
    project = tmp_path / "demo.kicad_pro"
    project.write_text(document, encoding="utf-8")
    config = cast(
        ProjectConfig,
        SimpleNamespace(kind=ProjectKind.SCHEMATIC, project=project.name, kicad_version="10.0.5"),
    )
    candidates = core_pin_matrix_relaxation_candidates(
        tmp_path, config, {project.name: digest(project)}
    )
    assert len(candidates) == 2
    assert candidates[0].evidence["source_sha256"] == (digest(project),)
    assert candidates[0].rule_id == "schematic.core_pin_conflict_relaxed"


def test_default_core_pairs_and_unrelated_relaxations_are_quiet() -> None:
    matrix = _matrix()
    matrix[0][0] = 1
    assert core_pin_matrix_relaxations(_document(matrix)) == ()
    assert core_pin_matrix_relaxations("{}") == ()


@pytest.mark.parametrize("fault", ("short", "row", "value", "boolean"))
def test_invalid_matrix_is_rejected(fault: str) -> None:
    matrix = _matrix()
    if fault == "short":
        matrix.pop()
    elif fault == "row":
        matrix[0].pop()
    elif fault == "value":
        matrix[0][0] = 4
    else:
        matrix[0][0] = True
    with pytest.raises(ValueError):
        core_pin_matrix_relaxations(_document(matrix))


def test_relaxation_direction_is_reported_without_duplicate_pairs() -> None:
    matrix = _matrix()
    matrix[8][1] = 1
    assert core_pin_matrix_relaxations(_document(matrix)) == (("output", "power_out", 2, 1),)


@pytest.mark.parametrize(
    ("first", "second", "names"),
    (
        (1, 9, ("output", "open_collector")),
        (1, 10, ("output", "open_emitter")),
        (3, 8, ("tri_state", "power_out")),
        (8, 9, ("power_out", "open_collector")),
        (8, 10, ("power_out", "open_emitter")),
    ),
)
def test_other_core_default_errors_cannot_be_relaxed(
    first: int, second: int, names: tuple[str, str]
) -> None:
    matrix = _matrix()
    matrix[first][second] = matrix[second][first] = 0
    assert core_pin_matrix_relaxations(_document(matrix)) == ((*names, 0, 0),)
