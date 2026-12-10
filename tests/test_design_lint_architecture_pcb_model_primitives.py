"""Guard ownership of shared model primitives and board-only PCB models."""

from __future__ import annotations

import ast
from pathlib import Path

import pytest

from kicad_tooling.hwrepo import models as shared_models
from kicad_tooling.hwrepo import pcb_board_only_footprint_models
from tests.lint_architecture_support import HWREPO, IMPLEMENTATION_MAX_LINES
from tests.lint_architecture_support import line_count as _line_count

pytestmark = [pytest.mark.design_lint, pytest.mark.pcb_lint, pytest.mark.architecture]

SHARED_MODEL_PRIMITIVE_NAMES = (
    "StrictModel",
    "Identifier",
    "ResistorReference",
    "Stm32PortPin",
    "Stm32SymbolPin",
    "Reference",
    "Digest",
    "NativePcbUuid",
    "GitCommit",
    "RepositoryPath",
    "NonEmptyText",
    "NetName",
    "UsbDataPortGroup",
    "TemplateVersion",
    "PositiveCount",
    "NonNegativeCount",
    "PositiveMeasure",
    "CapacitancePf",
    "NonNegativeCapacitancePf",
)

SHARED_MODEL_REGISTRY_MAX_LINES = 3_964


def test_board_only_footprint_models_have_a_theme_owner() -> None:
    names = ("PcbBoardOnlyFootprint", "PcbBoardOnlyFootprintCoverage")
    owner = HWREPO / "pcb_board_only_footprint_models.py"

    assert all(
        getattr(pcb_board_only_footprint_models, name).__module__.endswith(
            "pcb_board_only_footprint_models"
        )
        for name in names
    )
    assert _line_count(owner) < IMPLEMENTATION_MAX_LINES
    assert all(not hasattr(shared_models, name) for name in names)


def test_shared_model_primitives_have_one_definition_owner() -> None:
    def defined_names(path: Path) -> set[str]:
        tree = ast.parse(path.read_text(encoding="utf-8"), filename=path.name)
        names: set[str] = set()
        for node in tree.body:
            if isinstance(node, ast.ClassDef):
                names.add(node.name)
            elif isinstance(node, ast.Assign):
                names.update(target.id for target in node.targets if isinstance(target, ast.Name))
            elif isinstance(node, ast.AnnAssign) and isinstance(node.target, ast.Name):
                names.add(node.target.id)
        return names

    owner = HWREPO / "model_primitives.py"
    registry = HWREPO / "models.py"
    assert _line_count(owner) < IMPLEMENTATION_MAX_LINES
    assert set(SHARED_MODEL_PRIMITIVE_NAMES) <= defined_names(owner)
    assert not (set(SHARED_MODEL_PRIMITIVE_NAMES) & defined_names(registry))


def test_shared_model_registry_is_shrink_only() -> None:
    registry = HWREPO / "models.py"

    assert _line_count(registry) <= SHARED_MODEL_REGISTRY_MAX_LINES
