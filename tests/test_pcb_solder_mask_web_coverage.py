"""Deterministic source-bound checks for project solder-mask web requirements."""

from __future__ import annotations

from pathlib import Path
from types import SimpleNamespace
from typing import cast

import pytest
from pydantic import ValidationError

from kicad_tooling.hwrepo.design_lint_finding_models import DesignLintRuleOverride
from kicad_tooling.hwrepo.design_lint_policy_models import DesignLintPolicy
from kicad_tooling.hwrepo.evidence import digest
from kicad_tooling.hwrepo.pcb_solder_mask_web_coverage import (
    RULE_ID,
    solder_mask_web_requirement_candidates,
)
from kicad_tooling.hwrepo.pcb_solder_mask_web_models import PcbSolderMaskWebMap
from kicad_tooling.hwrepo.project_models import (
    ComponentIdentity,
    IgnoredChecks,
    ProjectConfig,
    ProjectKind,
    ProjectTestContract,
    SchematicValidationContract,
)

pytestmark = [
    pytest.mark.design_lint,
    pytest.mark.pcb_lint,
    pytest.mark.evidence_lint,
    pytest.mark.design_lint_rule(rule_id=RULE_ID),
]

BOARD = "projects/synthetic/controller.kicad_pcb"


def _board(setup: str, *, suffix: str = "") -> str:
    return f"(kicad_pcb (version 20241229) (generator pcbnew) {setup}){suffix}\n"


def _scan(
    tmp_path: Path,
    board_source: str,
    *,
    version: str = "10.0.5",
    mode: str = "review",
    requirement_um: int = 100,
):
    board_path = tmp_path / BOARD
    board_path.parent.mkdir(parents=True, exist_ok=True)
    board_path.write_text(board_source, encoding="utf-8")
    config = cast(
        ProjectConfig,
        SimpleNamespace(
            kind=ProjectKind.PCB,
            project="projects/synthetic/controller.kicad_pro",
            kicad_version=version,
        ),
    )
    policy = DesignLintPolicy(
        pcb_solder_mask_web_map=PcbSolderMaskWebMap(
            basis="Synthetic approved fabrication minimum",
            minimum_web_um=requirement_um,
        ),
        rules=(
            DesignLintRuleOverride(
                rule_id=RULE_ID,
                mode=mode,  # type: ignore[arg-type]
                reason="Synthetic rule-selection test",
            ),
        ),
    )
    hashes = {BOARD: digest(board_path)}
    candidates = solder_mask_web_requirement_candidates(
        tmp_path,
        config,
        policy,
        hashes,
    )
    return candidates, board_path, config, hashes, policy


def test_lower_native_minimum_is_reviewed_against_project_requirement(tmp_path: Path) -> None:
    (candidate,), board, _config, _hashes, _policy = _scan(
        tmp_path,
        _board("(setup (solder_mask_min_width 0.05))"),
    )

    assert candidate.rule_id == RULE_ID
    assert "0.050 mm" in candidate.message
    assert "0.100 mm" in candidate.message
    assert candidate.evidence["board_path"] == (BOARD,)
    assert candidate.evidence["board_sha256"] == (digest(board),)
    assert candidate.evidence["required_minimum_web_nm"] == ("100000",)
    assert candidate.evidence["configured_minimum_web_nm"] == ("50000",)
    assert candidate.evidence["kicad_version"] == ("10.0.5",)


@pytest.mark.parametrize("configured_mm", ("0.1", "0.100", "0.15"))
def test_matching_and_stronger_native_minimums_are_quiet(
    tmp_path: Path, configured_mm: str
) -> None:
    candidates, *_ = _scan(
        tmp_path,
        _board(f"(setup (solder_mask_min_width {configured_mm}))"),
    )

    assert candidates == ()


def test_missing_setting_uses_kicad_documented_zero_default(tmp_path: Path) -> None:
    (candidate,), *_ = _scan(tmp_path, _board("(setup (pad_to_mask_clearance 0.05))"))

    assert candidate.evidence["configured_minimum_web_nm"] == ("0",)
    assert "0.000 mm" in candidate.message


def test_explicit_zero_requirement_accepts_the_documented_no_minimum_decision(
    tmp_path: Path,
) -> None:
    candidates, *_ = _scan(
        tmp_path,
        _board("(setup (pad_to_mask_clearance 0.05))"),
        requirement_um=0,
    )

    assert candidates == ()


def test_negative_requirement_is_rejected() -> None:
    with pytest.raises(ValidationError, match="greater than or equal to 0"):
        PcbSolderMaskWebMap(
            basis="Synthetic invalid negative minimum",
            minimum_web_um=-1,
        )


@pytest.mark.parametrize(
    ("setup", "expected_issue"),
    (
        ("(setup (solder_mask_min_width nope))", "not a decimal value"),
        ("(setup (solder_mask_min_width -0.01))", "finite and nonnegative"),
        ("(setup (solder_mask_min_width 1e100))", "outside the supported numeric range"),
        ("(setup (solder_mask_min_width 0.0000001))", "more precise than one nanometer"),
        (
            "(setup (solder_mask_min_width 0.1) (solder_mask_min_width 0.2))",
            "multiple solder_mask_min_width values",
        ),
        (
            "(setup (solder_mask_min_width 0.1)) (setup (solder_mask_min_width 0.1))",
            "multiple setup records",
        ),
    ),
)
def test_malformed_or_ambiguous_settings_are_incomplete(
    tmp_path: Path, setup: str, expected_issue: str
) -> None:
    (candidate,), *_ = _scan(tmp_path, _board(setup))

    assert "coverage is incomplete" in candidate.message
    assert expected_issue in candidate.message
    assert candidate.evidence["configured_minimum_web_nm"] == ("<unavailable>",)


def test_unsupported_native_version_is_incomplete(tmp_path: Path) -> None:
    (candidate,), *_ = _scan(
        tmp_path,
        _board("(setup (solder_mask_min_width 0.2))"),
        version="10.0.8",
    )

    assert "unvalidated KiCad version '10.0.8'" in candidate.message
    assert candidate.evidence["configured_minimum_web_nm"] == ("<unavailable>",)


def test_board_outside_source_hash_inventory_is_incomplete(tmp_path: Path) -> None:
    candidates, _board_path, config, _hashes, policy = _scan(
        tmp_path,
        _board("(setup (solder_mask_min_width 0.2))"),
    )

    (candidate,) = solder_mask_web_requirement_candidates(tmp_path, config, policy, {})

    assert candidates == ()
    assert "not present in the source-hash inventory" in candidate.message
    assert candidate.evidence["board_sha256"] == ("<unavailable>",)


def test_stale_board_source_digest_is_rejected(tmp_path: Path) -> None:
    _candidates, board, config, hashes, policy = _scan(
        tmp_path,
        _board("(setup (solder_mask_min_width 0.2))"),
    )
    board.write_text(_board("(setup (solder_mask_min_width 0.05))"), encoding="utf-8")

    with pytest.raises(ValueError, match="differs from the source-bound hashes"):
        solder_mask_web_requirement_candidates(tmp_path, config, policy, hashes)


def test_disabled_rule_does_not_scan_or_emit(tmp_path: Path) -> None:
    candidates, *_ = _scan(
        tmp_path,
        "malformed source is not inspected",
        mode="off",
    )

    assert candidates == ()


def test_pcb_only_projects_are_out_of_scope(tmp_path: Path) -> None:
    _candidates, _board_path, config, hashes, policy = _scan(
        tmp_path,
        _board("(setup (solder_mask_min_width 0.05))"),
    )
    config.kind = ProjectKind.PCB_ONLY

    assert solder_mask_web_requirement_candidates(tmp_path, config, policy, hashes) == ()


def test_enabled_rule_requires_authored_requirement() -> None:
    with pytest.raises(ValueError, match="requires pcb_solder_mask_web_map"):
        DesignLintPolicy(
            rules=(
                DesignLintRuleOverride(
                    rule_id=RULE_ID,
                    mode="block",
                    reason="Synthetic missing requirement check",
                ),
            )
        )


def test_solder_mask_map_is_limited_to_authoritative_pcb_contracts() -> None:
    policy = DesignLintPolicy(
        pcb_solder_mask_web_map=PcbSolderMaskWebMap(
            basis="Synthetic project requirement",
            minimum_web_um=100,
        )
    )
    schematic = SchematicValidationContract(
        kind=ProjectKind.SCHEMATIC,
        expected_ignored_checks=IgnoredChecks(erc=(), drc=()),
    )

    with pytest.raises(
        ValidationError, match="PCB geometry maps require an authoritative PCB project"
    ):
        ProjectConfig(
            schema_version="1",
            kind=ProjectKind.SCHEMATIC,
            assurance_profile="development",
            not_for_manufacture=True,
            project_id="synthetic-schematic",
            component_identity=ComponentIdentity(required=False, part_ids=()),
            toolchain_id="synthetic-kicad-10",
            kicad_version="10.0.5",
            image="ghcr.io/kicad/kicad:10.0.5@sha256:" + "a" * 64,
            project="projects/synthetic/controller.kicad_pro",
            source_roots=("projects/synthetic",),
            required_inputs=(),
            validation=schematic,
            design_lint=policy,
        )

    with pytest.raises(
        ValidationError, match="PCB geometry maps require an authoritative PCB project"
    ):
        ProjectTestContract(validation=schematic, design_lint=policy)


def test_irrelevant_board_edit_changes_source_digest_without_changing_decision(
    tmp_path: Path,
) -> None:
    board = _board("(setup (solder_mask_min_width 0.05))")
    first, first_path, _config, _hashes, _policy = _scan(tmp_path / "first", board)
    second, second_path, _config, _hashes, _policy = _scan(
        tmp_path / "second",
        _board("(setup (solder_mask_min_width 0.05))", suffix="# unrelated source change"),
    )

    assert len(first) == len(second) == 1
    assert first[0].message == second[0].message
    assert (
        first[0].evidence["configured_minimum_web_nm"]
        == second[0].evidence["configured_minimum_web_nm"]
    )
    assert first[0].evidence["board_sha256"] == (digest(first_path),)
    assert second[0].evidence["board_sha256"] == (digest(second_path),)
    assert first[0].evidence["board_sha256"] != second[0].evidence["board_sha256"]
