"""Immutability contracts for staged design-lint evaluation requests."""

from __future__ import annotations

from typing import cast

import pytest

from kicad_tooling.hwrepo.contract_coach_models import ContractCoachReport
from kicad_tooling.hwrepo.design_lint_component_coverage import ComponentMapCoverageInputs
from kicad_tooling.hwrepo.design_lint_evaluation_types import DesignLintEvaluationRequest
from kicad_tooling.hwrepo.design_lint_pcb_drc_candidate_binding import (
    PcbDrcCandidateSourceIdentity,
)
from kicad_tooling.hwrepo.design_lint_policy_models import DesignLintPolicy
from kicad_tooling.hwrepo.design_lint_types import Candidate
from kicad_tooling.hwrepo.netlist_contract_models import NetlistContract
from kicad_tooling.hwrepo.project_models import ProjectKind

pytestmark = [pytest.mark.design_lint, pytest.mark.pcb_lint, pytest.mark.architecture]


def test_request_snapshots_legacy_pcb_candidate_sequences() -> None:
    candidate = Candidate(
        rule_id="pcb.custom_drc_rule_ignored",
        subject="rule: ignore",
        message="Review the ignored rule.",
        evidence={"source_path": ("board.kicad_dru",)},
    )
    dru_candidates = [candidate]
    native_candidates = [candidate]
    request = DesignLintEvaluationRequest(
        project_id="synthetic-pcb-drc",
        coach=ContractCoachReport(
            status="READY_FOR_REVIEW",
            project_id="synthetic-pcb-drc",
            observed=NetlistContract(components={}, nets={}),
            netlist_sha256="a" * 64,
        ),
        policy=DesignLintPolicy(),
        component_map_coverage=ComponentMapCoverageInputs(),
        pcb_dru_rule_candidates=cast(tuple[Candidate, ...], dru_candidates),
        pcb_native_drc_candidates=cast(tuple[Candidate, ...], native_candidates),
    )

    dru_candidates.clear()
    native_candidates.clear()

    assert request.pcb_dru_rule_candidates == (candidate,)
    assert request.pcb_native_drc_candidates == (candidate,)
    assert isinstance(request.pcb_dru_rule_candidates, tuple)
    assert isinstance(request.pcb_native_drc_candidates, tuple)


def test_pcb_drc_source_identity_snapshots_the_source_inventory() -> None:
    source_hashes = {"projects/controller.kicad_pro": "a" * 64}
    identity = PcbDrcCandidateSourceIdentity(
        project_id="synthetic-pcb-drc",
        project_kind=ProjectKind.PCB,
        kicad_version="10.0.5",
        source_hashes=source_hashes,
    )

    source_hashes["projects/controller.kicad_pro"] = "b" * 64

    assert identity.source_hashes["projects/controller.kicad_pro"] == "a" * 64
    with pytest.raises(TypeError):
        identity.source_hashes["projects/other.kicad_pro"] = "c" * 64
