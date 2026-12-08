"""Source-bound prompt for missing solder-mask minimum-web decisions."""

from __future__ import annotations

from pathlib import Path
from types import SimpleNamespace
from typing import cast

import pytest

from kicad_tooling.hwrepo.design_lint_finding_models import DesignLintRuleOverride
from kicad_tooling.hwrepo.design_lint_policy_models import DesignLintPolicy
from kicad_tooling.hwrepo.evidence import digest
from kicad_tooling.hwrepo.pcb_solder_mask_web_coverage import (
    UNCONFIGURED_RULE_ID,
    solder_mask_web_requirement_unconfigured_candidates,
)
from kicad_tooling.hwrepo.pcb_solder_mask_web_models import PcbSolderMaskWebMap
from kicad_tooling.hwrepo.project_models import ProjectConfig, ProjectKind

pytestmark = [
    pytest.mark.design_lint,
    pytest.mark.pcb_lint,
    pytest.mark.evidence_lint,
    pytest.mark.design_lint_rule(rule_id=UNCONFIGURED_RULE_ID),
]

BOARD = "projects/synthetic/controller.kicad_pcb"
BOARD_SOURCE = "(kicad_pcb (version 20241229) (generator pcbnew))\n"


def _setup(tmp_path: Path, *, version: str = "10.0.5"):
    board_path = tmp_path / BOARD
    board_path.parent.mkdir(parents=True, exist_ok=True)
    board_path.write_text(BOARD_SOURCE, encoding="utf-8")
    config = cast(
        ProjectConfig,
        SimpleNamespace(
            kind=ProjectKind.PCB,
            project="projects/synthetic/controller.kicad_pro",
            kicad_version=version,
        ),
    )
    return board_path, config, {BOARD: digest(board_path)}


def _policy(*, mode: str = "review", minimum_web_um: int | None = None) -> DesignLintPolicy:
    requirements = (
        None
        if minimum_web_um is None
        else PcbSolderMaskWebMap(
            basis=(
                "Synthetic decision: no specific fabricator minimum"
                if minimum_web_um == 0
                else "Synthetic approved fabrication minimum"
            ),
            minimum_web_um=minimum_web_um,
        )
    )
    return DesignLintPolicy(
        pcb_solder_mask_web_map=requirements,
        rules=(
            DesignLintRuleOverride(
                rule_id=UNCONFIGURED_RULE_ID,
                mode=mode,  # type: ignore[arg-type]
                reason="Exercise missing solder-mask decision coverage",
            ),
        ),
    )


def test_missing_decision_is_reviewed_against_source_bound_pcb(tmp_path: Path) -> None:
    board_path, config, hashes = _setup(tmp_path)

    (candidate,) = solder_mask_web_requirement_unconfigured_candidates(
        tmp_path,
        config,
        _policy(),
        hashes,
    )

    assert candidate.rule_id == UNCONFIGURED_RULE_ID
    assert "No project-authored" in candidate.message
    assert "minimum_web_um: 0" in candidate.message
    assert candidate.evidence["board_path"] == (BOARD,)
    assert candidate.evidence["board_sha256"] == (digest(board_path),)
    assert candidate.evidence["kicad_version"] == ("10.0.5",)
    assert candidate.evidence["required_minimum_web_nm"] == ("<missing>",)


def test_missing_decision_uses_catalog_default_without_policy_override(tmp_path: Path) -> None:
    _board_path, config, hashes = _setup(tmp_path)

    (candidate,) = solder_mask_web_requirement_unconfigured_candidates(
        tmp_path,
        config,
        DesignLintPolicy(),
        hashes,
    )

    assert candidate.rule_id == UNCONFIGURED_RULE_ID


@pytest.mark.parametrize("minimum_web_um", (0, 100))
def test_authored_minimum_or_explicit_zero_decision_closes_prompt(
    tmp_path: Path, minimum_web_um: int
) -> None:
    _board_path, config, hashes = _setup(tmp_path)

    assert (
        solder_mask_web_requirement_unconfigured_candidates(
            tmp_path,
            config,
            _policy(minimum_web_um=minimum_web_um),
            hashes,
        )
        == ()
    )


def test_irrelevant_board_edit_preserves_the_missing_decision_prompt(tmp_path: Path) -> None:
    board_path, config, hashes = _setup(tmp_path)
    (first,) = solder_mask_web_requirement_unconfigured_candidates(
        tmp_path,
        config,
        _policy(),
        hashes,
    )
    board_path.write_text(BOARD_SOURCE + "(general (thickness 1.6))\n", encoding="utf-8")
    updated_hashes = {BOARD: digest(board_path)}
    (second,) = solder_mask_web_requirement_unconfigured_candidates(
        tmp_path,
        config,
        _policy(),
        updated_hashes,
    )

    assert first.subject == second.subject
    assert first.message == second.message
    assert first.evidence["board_sha256"] != second.evidence["board_sha256"]


def test_absent_source_is_reported_as_incomplete_coverage(tmp_path: Path) -> None:
    _board_path, config, _hashes = _setup(tmp_path)

    (candidate,) = solder_mask_web_requirement_unconfigured_candidates(
        tmp_path,
        config,
        _policy(),
        {},
    )

    assert "not present in the source-hash inventory" in candidate.message
    assert candidate.evidence["board_sha256"] == ("<unavailable>",)


def test_unsupported_native_version_keeps_source_bound_review_open(tmp_path: Path) -> None:
    _board_path, config, hashes = _setup(tmp_path, version="10.0.8")

    (candidate,) = solder_mask_web_requirement_unconfigured_candidates(
        tmp_path,
        config,
        _policy(),
        hashes,
    )

    assert "not been validated for KiCad '10.0.8'" in candidate.message
    assert candidate.evidence["board_sha256"] == (digest(tmp_path / BOARD),)


def test_disabled_prompt_does_not_read_board_source(tmp_path: Path) -> None:
    _board_path, config, hashes = _setup(tmp_path)
    (tmp_path / BOARD).write_text("malformed source", encoding="utf-8")

    assert (
        solder_mask_web_requirement_unconfigured_candidates(
            tmp_path,
            config,
            _policy(mode="off"),
            hashes,
        )
        == ()
    )


def test_stale_source_digest_is_rejected(tmp_path: Path) -> None:
    board_path, config, hashes = _setup(tmp_path)
    board_path.write_text(BOARD_SOURCE + "(footprint)", encoding="utf-8")

    with pytest.raises(ValueError, match="differs from the source-bound hashes"):
        solder_mask_web_requirement_unconfigured_candidates(
            tmp_path,
            config,
            _policy(),
            hashes,
        )
