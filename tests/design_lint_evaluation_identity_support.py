"""Shared builders for design-lint evaluation identity regressions."""

from __future__ import annotations

from collections.abc import Mapping, MutableMapping
from operator import setitem
from typing import cast

from kicad_tooling.hwrepo.contract_coach_models import ContractCoachReport
from kicad_tooling.hwrepo.design_lint_component_coverage import ComponentMapCoverageInputs
from kicad_tooling.hwrepo.design_lint_evaluation_types import DesignLintEvaluationRequest
from kicad_tooling.hwrepo.design_lint_policy_models import DesignLintPolicy
from kicad_tooling.hwrepo.design_lint_rule_mode_index import DesignLintRuleModeIndex
from kicad_tooling.hwrepo.native_netlist_evidence_models import NativeNetlistEvidenceIdentity
from kicad_tooling.hwrepo.netlist_contract_models import NetlistContract
from kicad_tooling.hwrepo.project_models import ProjectKind


def _attempt_map_write(mapping: object, key: object, value: object) -> None:
    """Exercise runtime immutability past a Mapping-typed public interface."""
    setitem(cast(MutableMapping[object, object], mapping), key, value)


def _request(
    *,
    project_id: str,
    coach_project_id: str,
    source_hashes: Mapping[str, str] | None = None,
    native_summary: str | None = None,
    netlist_sha256: str | None = "a" * 64,
    native_netlist_evidence_identity: NativeNetlistEvidenceIdentity | None = None,
    policy: DesignLintPolicy | None = None,
    rule_modes: DesignLintRuleModeIndex | None = None,
) -> DesignLintEvaluationRequest:
    coach = ContractCoachReport(
        status="READY_FOR_REVIEW",
        project_id=coach_project_id,
        project_kind=ProjectKind.SCHEMATIC,
        source_hashes=(
            {"kicad/main.kicad_sch": "b" * 64} if source_hashes is None else source_hashes
        ),
        observed=NetlistContract(components={}, nets={}),
        netlist_sha256=netlist_sha256,
        native_summary=native_summary,
        native_status="PASS" if native_summary is not None else None,
    )
    selected_policy = DesignLintPolicy() if policy is None else policy
    return DesignLintEvaluationRequest(
        project_id=project_id,
        coach=coach,
        policy=selected_policy,
        component_map_coverage=ComponentMapCoverageInputs(),
        rule_modes=rule_modes,
        native_netlist_evidence_identity=native_netlist_evidence_identity,
    )
