"""Source-bound solder-mask minimum-web catalog reachability fixture."""

from __future__ import annotations

from pathlib import Path
from types import SimpleNamespace
from typing import cast

from kicad_tooling.hwrepo.design_lint_finding_models import DesignLintRuleOverride
from kicad_tooling.hwrepo.design_lint_policy_models import DesignLintPolicy
from kicad_tooling.hwrepo.evidence import digest
from kicad_tooling.hwrepo.pcb_solder_mask_web_coverage import (
    solder_mask_web_requirement_candidates,
    solder_mask_web_requirement_unconfigured_candidates,
)
from kicad_tooling.hwrepo.pcb_solder_mask_web_models import PcbSolderMaskWebMap
from kicad_tooling.hwrepo.project_models import ProjectConfig, ProjectKind


def pcb_solder_mask_web_rule_ids() -> frozenset[str]:
    """Reach configured comparison and default-REVIEW coverage prompt rules."""
    repository = Path(__file__).resolve().parents[2]
    relative = "tests/fixtures/design_lint/pcb-track-width-islands/fault.kicad_pcb"
    board_path = repository / relative
    config = cast(
        ProjectConfig,
        SimpleNamespace(
            kind=ProjectKind.PCB,
            project=relative.removesuffix(".kicad_pcb") + ".kicad_pro",
            kicad_version="10.0.5",
        ),
    )
    source_hashes = {relative: digest(board_path)}
    configured_policy = DesignLintPolicy(
        pcb_solder_mask_web_map=PcbSolderMaskWebMap(
            basis="Synthetic approved fabrication minimum",
            minimum_web_um=100,
        ),
        rules=(
            DesignLintRuleOverride(
                rule_id="pcb.solder_mask_web_requirement_coverage",
                mode="review",
                reason="Reach the authored setting comparison in catalog audit",
            ),
        ),
    )
    missing_policy = DesignLintPolicy()
    candidates = (
        *solder_mask_web_requirement_candidates(
            repository,
            config,
            configured_policy,
            source_hashes,
        ),
        *solder_mask_web_requirement_unconfigured_candidates(
            repository,
            config,
            missing_policy,
            source_hashes,
        ),
    )
    return frozenset(candidate.rule_id for candidate in candidates)
