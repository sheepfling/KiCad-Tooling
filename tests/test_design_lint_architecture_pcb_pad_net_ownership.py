"""Guard PCB pad-net predicate and model import ownership."""

from __future__ import annotations

import ast
from collections.abc import Mapping
from typing import get_type_hints

import pytest

from kicad_tooling.hwrepo import (
    models as shared_models,
)
from kicad_tooling.hwrepo import (
    pcb_pad_net_comparison,
    pcb_pad_net_models,
)
from tests.lint_architecture_support import HWREPO, IMPLEMENTATION_MAX_LINES
from tests.lint_architecture_support import line_count as _line_count

pytestmark = [pytest.mark.design_lint, pytest.mark.pcb_lint, pytest.mark.architecture]


def test_internal_pcb_pad_net_services_import_models_from_the_theme_owner() -> None:
    legacy_imports: list[str] = []
    for path in sorted(HWREPO.glob("*.py")):
        if path.name == "models.py":
            continue
        tree = ast.parse(path.read_text(encoding="utf-8"), filename=path.name)
        for node in ast.walk(tree):
            if (
                isinstance(node, ast.ImportFrom)
                and node.level == 1
                and node.module == "models"
                and any(alias.name == "PcbSchematicBoardPadNetMismatch" for alias in node.names)
            ):
                legacy_imports.append(path.name)
    assert not legacy_imports, (
        "Internal PCB services should import pad net models from their theme owner; "
        f"legacy imports: {sorted(set(legacy_imports))}"
    )


def test_pcb_pad_net_review_keeps_its_predicate_and_model_in_thematic_modules() -> None:
    model = pcb_pad_net_models.PcbSchematicBoardPadNetMismatch
    owner = pcb_pad_net_comparison

    assert model.__module__.endswith("pcb_pad_net_models")
    assert not hasattr(shared_models, "PcbSchematicBoardPadNetMismatch")
    assert _line_count(HWREPO / "pcb_pad_net_models.py") < IMPLEMENTATION_MAX_LINES
    assert _line_count(HWREPO / "pcb_pad_net_comparison.py") < IMPLEMENTATION_MAX_LINES
    assert callable(owner.compare_schematic_pcb_pad_nets)

    catalog = (HWREPO / "design-lint-rules.json").read_text(encoding="utf-8")
    assert (
        '"implementation_owner": "kicad_tooling/hwrepo/pcb_pad_net_comparison.py#'
        'compare_schematic_pcb_pad_nets"'
    ) in catalog


def test_schematic_pad_assignment_projection_has_a_named_read_only_contract() -> None:
    owner = pcb_pad_net_comparison
    expected = Mapping[tuple[str, str], str | None]

    assert owner.SchematicPadNetAssignments == expected
    assert get_type_hints(owner.schematic_pad_net_assignments)["return"] == expected
    touch_pad_source = (HWREPO / "pcb_touch_pad_clearance.py").read_text(encoding="utf-8")
    assert "from .pcb_pad_net_comparison import schematic_pad_net_assignments" in touch_pad_source
