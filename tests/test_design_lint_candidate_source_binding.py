"""Keep typed candidate evidence bound to the candidate netlist source."""

from __future__ import annotations

from dataclasses import replace
from typing import Literal

import pytest

from kicad_tooling.hwrepo.connector_coverage_models import (
    ConnectorCoverageReport,
)
from kicad_tooling.hwrepo.contract_coach_models import ContractCoachReport
from kicad_tooling.hwrepo.design_lint_candidate_inputs import MappedCandidateInputs
from kicad_tooling.hwrepo.design_lint_component_coverage import ComponentMapCoverageInputs
from kicad_tooling.hwrepo.design_lint_evaluation_preparation import prepare_evaluation
from kicad_tooling.hwrepo.design_lint_evaluation_types import DesignLintEvaluationRequest
from kicad_tooling.hwrepo.design_lint_pcb_drc_candidate_binding import (
    PcbDrcCandidateSourceIdentity,
    assess_pcb_drc_candidate_sources,
    bind_pcb_drc_candidate_sources,
)
from kicad_tooling.hwrepo.design_lint_pcb_drc_global_severity_candidate_evidence import (
    PcbDrcSeverityCandidate,
    PcbDrcSeverityFindingEvidence,
    SourceBoundPcbDrcSettings,
)
from kicad_tooling.hwrepo.design_lint_policy_models import DesignLintPolicy
from kicad_tooling.hwrepo.external_protection_models import (
    ExternalProtectionCoverageEntry,
    ExternalProtectionCoverageReport,
)
from kicad_tooling.hwrepo.netlist_contract_models import NetlistContract
from kicad_tooling.hwrepo.pcb_drc_project_settings import PcbDrcCheckSeverity
from kicad_tooling.hwrepo.project_models import ProjectKind
from tests.design_lint_candidate_inputs_support import candidate_inputs
from tests.design_lint_fixtures import i2c_netlist

pytestmark = [pytest.mark.design_lint, pytest.mark.architecture]


def _protection_report(
    netlist_sha256: str, *, status: Literal["BLOCKED", "UNDECLARED"] = "BLOCKED"
) -> ExternalProtectionCoverageReport:
    if status == "UNDECLARED":
        return ExternalProtectionCoverageReport(
            status="UNDECLARED",
            authored_map_configured=False,
            netlist_sha256=netlist_sha256,
            entries=(
                ExternalProtectionCoverageEntry(
                    connector_reference="J1",
                    connector_pin="J1.1",
                    status="UNDECLARED",
                ),
            ),
        )
    return ExternalProtectionCoverageReport(
        status=status,
        netlist_sha256=netlist_sha256,
        issue="Native source evidence is unavailable.",
    )


def _mapped_inputs(
    *,
    netlist_sha256: str,
    report_sha256: str,
    report_status: Literal["BLOCKED", "UNDECLARED"] = "BLOCKED",
) -> MappedCandidateInputs:
    return MappedCandidateInputs(
        external_protection=_protection_report(report_sha256, status=report_status),
        crystal_network=None,
        regulator_feedback=None,
        signal_divider=None,
        rc_filter=None,
        netlist_sha256=netlist_sha256,
    )


def test_mapped_coverage_rejects_a_report_from_another_netlist() -> None:
    with pytest.raises(ValueError, match="Actionable mapped coverage must match"):
        _mapped_inputs(
            netlist_sha256="a" * 64,
            report_sha256="b" * 64,
            report_status="UNDECLARED",
        )


def test_blocked_stale_coverage_remains_attached_to_the_current_netlist() -> None:
    mapped = _mapped_inputs(netlist_sha256="a" * 64, report_sha256="b" * 64)

    assert mapped.netlist_sha256 == "a" * 64
    assert mapped.external_protection is not None
    assert mapped.external_protection.status == "BLOCKED"
    assert mapped.external_protection.netlist_sha256 == "b" * 64


def test_candidate_bundle_rejects_a_mapped_group_from_another_netlist() -> None:
    inputs = candidate_inputs(i2c_netlist(), netlist_sha256="a" * 64)

    with pytest.raises(ValueError, match="Mapped candidate inputs must match"):
        replace(
            inputs,
            mapped=_mapped_inputs(netlist_sha256="b" * 64, report_sha256="b" * 64),
        )


def test_candidate_bundle_accepts_mapped_coverage_from_the_current_netlist() -> None:
    digest = "a" * 64
    inputs = candidate_inputs(i2c_netlist(), netlist_sha256=digest)

    matched = replace(
        inputs,
        mapped=_mapped_inputs(netlist_sha256=digest, report_sha256=digest),
    )

    assert matched.mapped.netlist_sha256 == matched.netlist_sha256


def test_candidate_bundle_rejects_connector_coverage_from_another_netlist() -> None:
    inputs = candidate_inputs(i2c_netlist(), netlist_sha256="a" * 64)
    stale = ConnectorCoverageReport(
        status="INCOMPLETE",
        scope="Synthetic connector inventory",
        netlist_sha256="b" * 64,
    )

    with pytest.raises(ValueError, match="Connector candidate coverage must match"):
        replace(inputs, connector=replace(inputs.connector, coverage=stale))


def _drc_severity_candidate(
    *, source_path: str = "projects/controller.kicad_pro", source_sha256: str = "a" * 64
) -> PcbDrcSeverityCandidate:
    check = PcbDrcCheckSeverity("unconnected_items", "ignore")
    source = PcbDrcSeverityFindingEvidence(
        settings=SourceBoundPcbDrcSettings(
            project_path=source_path,
            source_sha256=source_sha256,
            project_kind=ProjectKind.PCB,
            kicad_version="10.0.5",
            configured_severities=(check,),
        ),
        configured_check=check,
        category="core",
        rule_id="pcb.core_drc_check_ignored",
    )
    return PcbDrcSeverityCandidate.from_source_evidence(
        source,
        subject="unconnected_items",
        message="Review ignored DRC check.",
    )


def test_direct_pcb_drc_candidate_requires_current_source_identity() -> None:
    candidate = _drc_severity_candidate()

    issues = bind_pcb_drc_candidate_sources(
        candidates=(candidate,),
        project_id="synthetic-pcb",
        coach_project_id="synthetic-pcb",
        coach_project_kind=ProjectKind.PCB,
        coach_source_hashes={"projects/controller.kicad_pro": "a" * 64},
        current_source=None,
    )

    assert issues
    assert "no current project source identity" in issues[0]


def test_direct_pcb_drc_candidate_matches_current_source_identity() -> None:
    candidate = _drc_severity_candidate()
    current = PcbDrcCandidateSourceIdentity(
        project_id="synthetic-pcb",
        project_kind=ProjectKind.PCB,
        kicad_version="10.0.5",
        source_hashes={"projects/controller.kicad_pro": "a" * 64},
    )

    issues = bind_pcb_drc_candidate_sources(
        candidates=(candidate,),
        project_id="synthetic-pcb",
        coach_project_id="synthetic-pcb",
        coach_project_kind=ProjectKind.PCB,
        coach_source_hashes={"projects/controller.kicad_pro": "a" * 64},
        current_source=current,
    )

    assert issues == ()


def test_direct_pcb_drc_candidate_rejects_stale_source_digest() -> None:
    candidate = _drc_severity_candidate()
    current = PcbDrcCandidateSourceIdentity(
        project_id="synthetic-pcb",
        project_kind=ProjectKind.PCB,
        kicad_version="10.0.5",
        source_hashes={"projects/controller.kicad_pro": "b" * 64},
    )

    issues = bind_pcb_drc_candidate_sources(
        candidates=(candidate,),
        project_id="synthetic-pcb",
        coach_project_id="synthetic-pcb",
        coach_project_kind=ProjectKind.PCB,
        coach_source_hashes={"projects/controller.kicad_pro": "b" * 64},
        current_source=current,
    )

    assert any("differs from the current project source inventory" in issue for issue in issues)

    assessment = assess_pcb_drc_candidate_sources(
        candidates=(candidate,),
        project_id="synthetic-pcb",
        coach_project_id="synthetic-pcb",
        coach_project_kind=ProjectKind.PCB,
        coach_source_hashes={"projects/controller.kicad_pro": "b" * 64},
        current_source=current,
    )
    assert assessment.evidence is not None
    assert assessment.evidence.current_source is not None
    assert assessment.evidence.current_source.source_hashes["projects/controller.kicad_pro"] == (
        "b" * 64
    )
    candidate_inputs = assessment.evidence.candidates[0].source_inputs
    assert candidate_inputs is not None
    source_input = candidate_inputs[0]
    assert source_input.path == "projects/controller.kicad_pro"
    assert source_input.sha256 == "a" * 64
    assert assessment.evidence.failures[-1].code == "candidate_source_missing_or_stale"
    assert assessment.evidence.failures[-1].source_path == "projects/controller.kicad_pro"


def test_evaluation_blocks_direct_drc_candidate_without_source_identity() -> None:
    candidate = _drc_severity_candidate()
    request = DesignLintEvaluationRequest(
        project_id="synthetic-pcb",
        coach=ContractCoachReport(
            status="READY_FOR_REVIEW",
            project_id="synthetic-pcb",
            project_kind=ProjectKind.PCB,
            source_hashes={"projects/controller.kicad_pro": "a" * 64},
            observed=NetlistContract(components={}, nets={}),
            netlist_sha256="a" * 64,
        ),
        policy=DesignLintPolicy(),
        component_map_coverage=ComponentMapCoverageInputs(),
        pcb_native_drc_candidates=(candidate,),
    )

    result = prepare_evaluation(request)

    assert result.prepared is None
    assert result.report is not None
    assert result.report.status == "BLOCKED"
    assert "no current project source identity" in result.report.issues[0]
    assert result.report.source_hashes == request.coach.source_hashes
    assert result.report.status_basis is not None
    cause = result.report.status_basis.causes[0]
    binding = cause.pcb_drc_candidate_source_binding
    assert binding is not None
    assert binding.requested_project_id == "synthetic-pcb"
    assert binding.coach_project_id == "synthetic-pcb"
    assert binding.current_source is None
    assert binding.candidates[0].rule_id == candidate.rule_id
    candidate_inputs = binding.candidates[0].source_inputs
    assert candidate_inputs is not None
    source_input = candidate_inputs[0]
    assert source_input.path == "projects/controller.kicad_pro"
    assert source_input.sha256 == "a" * 64
    assert binding.failures[0].code == "current_source_missing"

    restored = type(result.report).model_validate_json(result.report.model_dump_json())
    assert restored.status_basis == result.report.status_basis
    assert restored.source_hashes == result.report.source_hashes

    payload = result.report.model_dump(mode="python")
    payload["project_id"] = "another-project"
    with pytest.raises(ValueError, match="must match the report project"):
        type(result.report).model_validate(payload)

    payload = result.report.model_dump(mode="python")
    payload["source_hashes"] = {"projects/controller.kicad_pro": "b" * 64}
    with pytest.raises(ValueError, match="must match the report source hashes"):
        type(result.report).model_validate(payload)
