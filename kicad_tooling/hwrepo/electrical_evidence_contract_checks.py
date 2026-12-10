"""Re-evaluate retained typed electrical requirements against source evidence."""

from __future__ import annotations

from dataclasses import dataclass
from pathlib import Path
from typing import TypeAlias

import kicad_tooling.hwrepo.electrical_analysis_contract_models as electrical_contracts

from .electrical import power_budget_checks
from .electrical_analysis_contract_models import ElectricalAnalysisContract
from .electrical_netlist_contract_replay import (
    retained_grounding_checks,
    retained_post_pcb_netlist_checks,
)
from .electrical_pcb_retained_replay import (
    capture_current_board_source,
    replay_retained_pcb_evidence,
)
from .electrical_report_models import ElectricalAnalysisReport, ElectricalCheck
from .grounding_connector_return_coverage import (
    source_bound_grounding_connector_return_coverage_check,
)
from .grounding_models import GroundingAnalysis
from .native_netlist_evidence import read_bound_native_netlist
from .native_netlist_evidence_models import NativeNetlistEvidenceIdentity
from .netlist_contract_models import NetlistContract
from .pcb_connectivity_snapshot import PcbConnectivitySnapshot
from .pcb_test_access_board import (
    PcbTestAccessBoardCapture,
)
from .pcb_test_access_models import PcbAccessProbeRequestSet
from .project_configuration_sources import ProjectConfigurationSources
from .project_models import (
    ProjectConfig,
    ProjectKind,
)
from .release_contract_models import EvidenceFile
from .test_access import (
    evaluate_test_access_checks,
    pcb_access_probe_request_set,
    pcb_accessibility_checks,
    pcb_probe_envelope_checks,
)

ElectricalAnalysisState: TypeAlias = (
    electrical_contracts.AnalysisNotApplicable | electrical_contracts.AnalysisPending
)


@dataclass(frozen=True, slots=True)
class RetainedElectricalContractReplay:
    """Named output of replaying the retained electrical contract."""

    checks: tuple[ElectricalCheck, ...]
    requires_pcb_connectivity: bool
    native_netlist_identity: NativeNetlistEvidenceIdentity | None


def retained_test_access_checks(
    *,
    config: ProjectConfig,
    test_access: electrical_contracts.TestAccessAnalysis | ElectricalAnalysisState | None,
    netlist: NetlistContract | None,
    access_probe_requests: PcbAccessProbeRequestSet | None,
    access_probe_snapshot: PcbConnectivitySnapshot | None,
    board_capture: PcbTestAccessBoardCapture | None = None,
) -> tuple[ElectricalCheck, ...]:
    """Recheck retained schematic and PCB test-access evidence against current intent."""
    checks: list[ElectricalCheck] = []
    if test_access is None:
        raise ValueError("Test-access requirements remain pending")
    match test_access.mode:
        case "required":
            assert netlist is not None
            checks.extend(evaluate_test_access_checks(test_access, netlist))
            pcb_accessibility = test_access.pcb_accessibility
            match pcb_accessibility.mode:
                case "required":
                    if config.kind is not ProjectKind.PCB:
                        raise ValueError(
                            "PCB access requirements need an authoritative PCB project"
                        )
                    if board_capture is None:
                        raise ValueError("Current PCB test-access source capture is missing")
                    checks.extend(
                        pcb_accessibility_checks(test_access, pcb_accessibility, board_capture)
                    )
                case "not_applicable":
                    checks.append(
                        ElectricalCheck(
                            id="test-access/pcb-accessibility",
                            status="NOT_APPLICABLE",
                            detail=pcb_accessibility.reason,
                        )
                    )
                case "pending":
                    raise ValueError("PCB test-access requirements remain pending")
        case "not_applicable":
            checks.extend(
                (
                    ElectricalCheck(
                        id="test-access/schematic",
                        status="NOT_APPLICABLE",
                        detail=test_access.reason,
                    ),
                    ElectricalCheck(
                        id="test-access/pcb-accessibility",
                        status="NOT_APPLICABLE",
                        detail=test_access.reason,
                    ),
                )
            )
        case "pending":
            raise ValueError("Test-access requirements remain pending")
    if access_probe_requests is not None:
        if test_access.mode != "required":
            raise ValueError("PCB probe-envelope evidence has no required access contract")
        if access_probe_snapshot is None:
            raise ValueError("Retained PCB probe-envelope observations are missing")
        checks.extend(pcb_probe_envelope_checks(test_access, access_probe_snapshot))
    return tuple(checks)


def retained_electrical_contract_checks(
    root: Path,
    config: ProjectConfig,
    contract: ElectricalAnalysisContract,
    report: ElectricalAnalysisReport,
    native: EvidenceFile,
    configuration_sources: ProjectConfigurationSources,
    artifact_directory: Path,
) -> RetainedElectricalContractReplay:
    """Compare retained contract dispositions and artifacts with native evidence."""
    needs_netlist = contract.requires_schematic_netlist
    netlist_evidence = (
        read_bound_native_netlist(root, native, configuration_sources) if needs_netlist else None
    )
    netlist = netlist_evidence.observed if netlist_evidence is not None else None
    native_identity = netlist_evidence.identity if netlist_evidence is not None else None
    access_probe_requests = (
        pcb_access_probe_request_set(contract.test_access)
        if contract.test_access is not None and contract.test_access.mode == "required"
        else None
    )
    board_capture = capture_current_board_source(
        root=root,
        config=config,
        return_paths=contract.pcb_return_paths,
        test_access=contract.test_access,
        access_probe_requests=access_probe_requests,
    )
    checks = list(retained_grounding_checks(contract.grounding, netlist))
    if (
        isinstance(contract.grounding, GroundingAnalysis)
        and contract.grounding.connector_return_scope is not None
    ):
        checks.append(
            source_bound_grounding_connector_return_coverage_check(
                root,
                config,
                contract.grounding,
                netlist,
                netlist_sha256=(
                    None if native_identity is None else native_identity.netlist_sha256
                ),
                project_manifest_sha256=configuration_sources.identity.project_manifest.sha256,
            )
        )
    pcb_replay = replay_retained_pcb_evidence(
        config=config,
        report=report,
        artifact_directory=artifact_directory,
        return_paths=contract.pcb_return_paths,
        access_probe_requests=access_probe_requests,
        board_capture=board_capture,
    )
    checks.extend(pcb_replay.checks)
    checks.extend(
        retained_post_pcb_netlist_checks(
            root,
            config,
            contract,
            netlist,
            netlist_sha256=None if native_identity is None else native_identity.netlist_sha256,
            project_manifest_sha256=configuration_sources.identity.project_manifest.sha256,
        )
    )
    checks.extend(
        retained_test_access_checks(
            config=config,
            test_access=contract.test_access,
            netlist=netlist,
            access_probe_requests=access_probe_requests,
            access_probe_snapshot=pcb_replay.access_probe_snapshot,
            board_capture=board_capture,
        )
    )
    match contract.high_frequency:
        case electrical_contracts.AnalysisNotApplicable(reason=reason):
            checks.append(
                ElectricalCheck(
                    id="high-frequency",
                    status="NOT_APPLICABLE",
                    detail=reason,
                )
            )
        case electrical_contracts.HighFrequencyAnalysis() | electrical_contracts.AnalysisPending():
            pass
    checks.extend(power_budget_checks(contract.power))

    return RetainedElectricalContractReplay(
        checks=tuple(checks),
        requires_pcb_connectivity=pcb_replay.requires_pcb_connectivity,
        native_netlist_identity=native_identity,
    )
