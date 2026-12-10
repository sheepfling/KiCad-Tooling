"""Evaluate electrical PCB and test-access requirements from typed evidence."""

from __future__ import annotations

from pathlib import Path
from typing import Annotated, TypeAlias

from pydantic import Field, model_validator

from .analysis_state_models import AnalysisNotApplicable, AnalysisPending
from .contracts import repo_path
from .electrical_netlist_evidence import ElectricalNetlistEvidence
from .electrical_pcb_evidence import (
    ElectricalPcbEvidence,
    PcbEvidenceNotRequested,
    PcbEvidenceObserved,
    PcbEvidenceUnavailable,
)
from .electrical_report_models import ElectricalCheck
from .evidence import digest
from .model_primitives import Digest, Identifier, StrictModel
from .pcb_return_path_checks import pcb_return_path_checks
from .pcb_return_path_models import PcbReturnPathsAnalysis
from .pcb_test_access_board import capture_pcb_test_access_board
from .pcb_test_access_models import PcbAccessAnalysis, TestAccessAnalysis
from .project_models import ProjectConfig, ProjectKind
from .test_access import (
    evaluate_test_access_checks,
    pcb_access_probe_request_set,
    pcb_accessibility_checks,
    pcb_probe_envelope_checks,
)

PcbReturnPathsRequirement: TypeAlias = Annotated[
    PcbReturnPathsAnalysis | AnalysisPending | AnalysisNotApplicable,
    Field(discriminator="mode"),
]
TestAccessRequirement: TypeAlias = Annotated[
    TestAccessAnalysis | AnalysisPending | AnalysisNotApplicable,
    Field(discriminator="mode"),
]


class ElectricalPcbReturnEvaluationRequest(StrictModel):
    """Only the project, return requirement, and its native PCB evidence."""

    project_id: Identifier
    root: Path
    config: ProjectConfig
    requirement: PcbReturnPathsRequirement
    evidence: ElectricalPcbEvidence
    expected_probe_sha256: Digest | None = None

    @model_validator(mode="after")
    def project_and_capture_match(self) -> ElectricalPcbReturnEvaluationRequest:
        if self.config.project_id != self.project_id or self.evidence.project_id != self.project_id:
            raise ValueError("PCB return requirements and evidence belong to another project")
        if self.requirement.mode == "required" and self.evidence.state == "NOT_REQUESTED":
            raise ValueError("Configured PCB return requirements need a requested capture")
        if (
            self.requirement.mode == "required"
            and self.evidence.state == "OBSERVED"
            and self.expected_probe_sha256 is None
        ):
            raise ValueError("PCB return evidence needs the expected native probe digest")
        return self


class ElectricalTestAccessEvaluationRequest(StrictModel):
    """Schematic access, board access, and probe evidence for one project."""

    project_id: Identifier
    root: Path
    config: ProjectConfig
    requirement: TestAccessRequirement | None
    netlist_evidence: ElectricalNetlistEvidence
    pcb_evidence: ElectricalPcbEvidence

    @model_validator(mode="after")
    def project_and_capture_match(self) -> ElectricalTestAccessEvaluationRequest:
        if self.config.project_id != self.project_id:
            raise ValueError("Test-access configuration belongs to another project")
        if self.netlist_evidence.project_id != self.project_id:
            raise ValueError("Test-access netlist evidence belongs to another project")
        if self.pcb_evidence.project_id != self.project_id:
            raise ValueError("Test-access PCB evidence belongs to another project")
        if self.requirement is not None and self.requirement.mode == "required":
            if self.netlist_evidence.state == "NOT_REQUESTED":
                raise ValueError("Configured test-access requirements need a netlist capture")
            if (
                pcb_access_probe_request_set(self.requirement) is not None
                and self.pcb_evidence.state == "NOT_REQUESTED"
            ):
                raise ValueError("Configured probe envelopes need a requested PCB capture")
        return self


def evaluate_pcb_return_paths(
    request: ElectricalPcbReturnEvaluationRequest,
) -> tuple[ElectricalCheck, ...]:
    """Evaluate return paths while retaining unavailable and wrong-source states."""
    requirement = request.requirement
    match requirement:
        case AnalysisPending(reason=reason):
            return (ElectricalCheck(id="pcb-return-paths", status="NOT_CONFIGURED", detail=reason),)
        case AnalysisNotApplicable(reason=reason):
            return (ElectricalCheck(id="pcb-return-paths", status="NOT_APPLICABLE", detail=reason),)
        case PcbReturnPathsAnalysis():
            pass
    if request.config.kind is not ProjectKind.PCB:
        return (
            ElectricalCheck(
                id="pcb-return-paths/source",
                status="FAIL",
                detail="PCB return-path requirements need an authoritative PCB project.",
            ),
        )
    match request.evidence:
        case PcbEvidenceUnavailable(reason=reason):
            return (
                ElectricalCheck(
                    id="pcb-return-paths/native-probe", status="NOT_RUN", detail=reason
                ),
            )
        case PcbEvidenceNotRequested():
            return (
                ElectricalCheck(
                    id="pcb-return-paths/native-probe",
                    status="NOT_RUN",
                    detail="KiCad native PCB probing was not requested.",
                ),
            )
        case PcbEvidenceObserved(snapshot=snapshot):
            pass
    assert request.expected_probe_sha256 is not None
    board_path = repo_path(request.root, request.config.project).with_suffix(".kicad_pcb")
    return pcb_return_path_checks(
        requirement,
        snapshot,
        board_sha256=digest(board_path),
        kicad_version=request.config.kicad_version,
        image=request.config.image,
        probe_sha256=request.expected_probe_sha256,
    )


def evaluate_electrical_test_access(
    request: ElectricalTestAccessEvaluationRequest,
) -> tuple[ElectricalCheck, ...]:
    """Evaluate schematic, pad-access, and probe-envelope stages in report order."""
    requirement = request.requirement
    match requirement:
        case AnalysisPending(reason=reason):
            return (
                ElectricalCheck(id="test-access/schematic", status="NOT_CONFIGURED", detail=reason),
                ElectricalCheck(
                    id="test-access/pcb-accessibility", status="NOT_CONFIGURED", detail=reason
                ),
            )
        case AnalysisNotApplicable(reason=reason):
            return (
                ElectricalCheck(id="test-access/schematic", status="NOT_APPLICABLE", detail=reason),
                ElectricalCheck(
                    id="test-access/pcb-accessibility", status="NOT_APPLICABLE", detail=reason
                ),
            )
        case None:
            detail_schematic = (
                "No test_access requirement or explicit not-applicable decision is "
                "recorded in tests/electrical.json."
            )
            detail_pcb = (
                "No PCB test-access requirements or explicit not-applicable decision "
                "is recorded in tests/electrical.json."
            )
            return (
                ElectricalCheck(
                    id="test-access/schematic", status="NOT_CONFIGURED", detail=detail_schematic
                ),
                ElectricalCheck(
                    id="test-access/pcb-accessibility", status="NOT_CONFIGURED", detail=detail_pcb
                ),
            )
        case TestAccessAnalysis():
            pass

    checks: list[ElectricalCheck] = []
    if request.netlist_evidence.state == "OBSERVED":
        checks.extend(evaluate_test_access_checks(requirement, request.netlist_evidence.observed))
    else:
        checks.append(
            ElectricalCheck(
                id="test-access/schematic",
                status="FAIL",
                detail="No current source-bound netlist; inspect netlist-evidence.json.",
            )
        )

    pcb_accessibility = requirement.pcb_accessibility
    match pcb_accessibility:
        case AnalysisPending(reason=reason):
            checks.append(
                ElectricalCheck(
                    id="test-access/pcb-accessibility",
                    status="NOT_CONFIGURED",
                    detail=reason,
                )
            )
        case AnalysisNotApplicable(reason=reason):
            checks.append(
                ElectricalCheck(
                    id="test-access/pcb-accessibility",
                    status="NOT_APPLICABLE",
                    detail=reason,
                )
            )
        case PcbAccessAnalysis():
            if request.config.kind is not ProjectKind.PCB:
                checks.append(
                    ElectricalCheck(
                        id="test-access/pcb-accessibility/source",
                        status="FAIL",
                        detail="PCB access evidence is required, but this project has no PCB project kind.",
                    )
                )
            else:
                board_path = repo_path(request.root, request.config.project).with_suffix(
                    ".kicad_pcb"
                )
                board_source = capture_pcb_test_access_board(board_path)
                checks.extend(
                    pcb_accessibility_checks(requirement, pcb_accessibility, board_source)
                )

    if pcb_access_probe_request_set(requirement) is not None:
        if request.config.kind is not ProjectKind.PCB:
            checks.append(
                ElectricalCheck(
                    id="test-access/pcb-probe-envelope/source",
                    status="FAIL",
                    detail="Probe-envelope evidence requires an authoritative PCB project.",
                )
            )
        else:
            match request.pcb_evidence:
                case PcbEvidenceObserved(snapshot=snapshot):
                    checks.extend(pcb_probe_envelope_checks(requirement, snapshot))
                case PcbEvidenceUnavailable(reason=reason):
                    checks.append(
                        ElectricalCheck(
                            id="test-access/pcb-probe-envelope/native-probe",
                            status="NOT_RUN",
                            detail=reason,
                        )
                    )
                case PcbEvidenceNotRequested():
                    checks.append(
                        ElectricalCheck(
                            id="test-access/pcb-probe-envelope/native-probe",
                            status="NOT_RUN",
                            detail="KiCad native PCB probing did not produce evidence.",
                        )
                    )
    return tuple(checks)
