"""Keep the PCB clearance-minimum policy and predicate in theme-owned modules."""

from __future__ import annotations

import ast
import json

import pytest
from pydantic import ValidationError

from kicad_tooling.hwrepo.design_lint_policy_models import DesignLintPolicy
from kicad_tooling.hwrepo.pcb_clearance_minimum_models import PcbClearanceMinimumMap
from kicad_tooling.hwrepo.project_models import (
    ComponentIdentity,
    IgnoredChecks,
    PcbOnlyValidationContract,
    ProjectConfig,
    ProjectKind,
    ProjectTestContract,
    SchematicValidationContract,
)
from tests.lint_architecture_support import HWREPO, IMPLEMENTATION_MAX_LINES, line_count

pytestmark = [pytest.mark.design_lint, pytest.mark.pcb_lint, pytest.mark.architecture]

_OWNERS = (
    "design_lint_pcb_clearance_minimum_evidence.py",
    "pcb_clearance_minimum_models.py",
    "pcb_clearance_minimum_review.py",
    "pcb_drc_project_settings.py",
)


def test_clearance_minimum_owners_and_regressions_stay_below_review_limit() -> None:
    sizes = {name: line_count(HWREPO / name) for name in _OWNERS}
    test_files = (
        "test_pcb_clearance_minimum.py",
        "test_pcb_clearance_minimum_native.py",
        "test_design_lint_mcp_parity_pcb_clearance_minimum.py",
    )

    assert all((HWREPO / name).is_file() for name in _OWNERS)
    oversized = {name: count for name, count in sizes.items() if count >= IMPLEMENTATION_MAX_LINES}
    assert not oversized, f"Keep clearance-minimum owners below 500 lines: {oversized}"
    assert all(line_count(HWREPO.parent.parent / "tests" / name) < 500 for name in test_files)


def test_policy_and_predicate_import_clearance_map_from_theme_owner() -> None:
    for path in (
        HWREPO / "design_lint_policy_models.py",
        HWREPO / "design_lint_pcb_clearance_minimum_evidence.py",
    ):
        tree = ast.parse(path.read_text(encoding="utf-8"))
        assert any(
            isinstance(node, ast.ImportFrom)
            and node.module == "pcb_clearance_minimum_models"
            and any(alias.name == "PcbClearanceMinimumMap" for alias in node.names)
            for node in ast.walk(tree)
        )


def test_catalog_points_to_clearance_predicate_and_native_lane() -> None:
    document = json.loads((HWREPO / "design-lint-rules.json").read_text(encoding="utf-8"))
    rule = next(
        item
        for item in document["rules"]
        if item["rule_id"] == "pcb.clearance_minimum_underconfigured"
    )
    owner = "kicad_tooling/hwrepo/pcb_clearance_minimum_review.py#clearance_minimum_candidates"

    assert rule["theme"] == "pcb"
    assert rule["implementation_owner"] == owner
    assert owner in rule["implementation_refs"]
    assert rule["required_native_fixtures"] == ["KICAD_RUN_NATIVE_PCB_CLEARANCE_MINIMUM_FIXTURES"]


def test_clearance_minimum_map_requires_an_authoritative_pcb() -> None:
    policy = DesignLintPolicy(
        pcb_clearance_minimum_map=PcbClearanceMinimumMap(
            basis="Synthetic reviewed requirement",
            minimum_clearance_nm=300_000,
        )
    )
    with pytest.raises(ValidationError, match="PCB geometry maps require an authoritative PCB"):
        ProjectConfig(
            schema_version="1",
            kind=ProjectKind.PCB_ONLY,
            assurance_profile="development",
            not_for_manufacture=True,
            project_id="synthetic-pcb-only",
            component_identity=ComponentIdentity(required=False, part_ids=()),
            toolchain_id="kicad-10",
            kicad_version="10.0.5",
            image="example.invalid/kicad:10.0.5",
            project="projects/synthetic/board.kicad_pro",
            source_roots=("projects/synthetic",),
            required_inputs=(),
            validation=PcbOnlyValidationContract(
                kind=ProjectKind.PCB_ONLY,
                expected_ignored_checks=IgnoredChecks(erc=(), drc=()),
            ),
            design_lint=policy,
        )
    with pytest.raises(ValidationError, match="PCB geometry maps require an authoritative PCB"):
        ProjectTestContract(
            validation=SchematicValidationContract(
                kind=ProjectKind.SCHEMATIC,
                expected_ignored_checks=IgnoredChecks(erc=(), drc=()),
            ),
            design_lint=policy,
        )
