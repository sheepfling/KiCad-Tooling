"""Render one authored return domain against retained native PCB copper."""

from __future__ import annotations

from pathlib import Path
from typing import Literal
from uuid import uuid4

from .contracts import write_model
from .electrical_analysis_contract_models import ElectricalAnalysisContract
from .electrical_report_models import ElectricalCheck
from .electrical_view_evidence import load_electrical_view_evidence
from .evidence import digest
from .pcb_connectivity_evidence import load_pcb_connectivity_evidence
from .pcb_connectivity_snapshot import PcbConnectivitySnapshot
from .pcb_copper_components import PcbCopperComponentsForPads, copper_components_for_pads
from .pcb_return_path_checks import pcb_return_path_checks
from .pcb_return_path_models import PcbReturnDomainRequirement, PcbReturnPathsAnalysis
from .pcb_return_path_view_html import render_pcb_return_path_view
from .pcb_return_path_view_models import (
    PcbReturnPathViewReport,
    ReturnPathBond,
    ReturnPathEndpoint,
)
from .project_models import ProjectConfig
from .source_bound_receipt_publication import staged_source_bound_receipt
from .source_state_models import freeze_path_digest_inventory

MAX_DOMAIN_ENDPOINTS = 200


def _endpoints(
    domain: PcbReturnDomainRequirement,
    snapshot: PcbConnectivitySnapshot | None,
    copper_components: PcbCopperComponentsForPads | None,
) -> tuple[ReturnPathEndpoint, ...]:
    pads = {} if snapshot is None else {item.pad.casefold(): item for item in snapshot.pads}
    result: list[ReturnPathEndpoint] = []
    for expected in domain.endpoints:
        observed = pads.get(expected.pad.casefold())
        if snapshot is None:
            status = "UNREVIEWED"
        elif observed is None:
            status = "MISSING"
        elif observed.net != expected.net:
            status = "DIFFERENT_NET"
        elif observed.footprint != expected.footprint:
            status = "DIFFERENT_FOOTPRINT"
        elif observed.dnp:
            status = "DNP"
        else:
            status = "MATCHED"
        result.append(
            ReturnPathEndpoint(
                pad=expected.pad,
                expected_net=expected.net,
                expected_footprint=expected.footprint,
                observed_net=None if observed is None else observed.net,
                observed_footprint=None if observed is None else observed.footprint,
                dnp=None if observed is None else observed.dnp,
                positions_nm=() if observed is None else observed.positions_nm,
                copper_component=(
                    None
                    if copper_components is None
                    else copper_components.component_id_by_casefolded_pad.get(
                        expected.pad.casefold()
                    )
                ),
                status=status,
            )
        )
    return tuple(result)


def _check_by_id(checks: tuple[ElectricalCheck, ...], check_id: str) -> ElectricalCheck | None:
    return next((item for item in checks if item.id == check_id), None)


def _check_status(check: ElectricalCheck | None) -> Literal["PASS", "FAIL", "UNREVIEWED"]:
    if check is None:
        return "UNREVIEWED"
    if check.status == "PASS":
        return "PASS"
    if check.status == "FAIL":
        return "FAIL"
    return "UNREVIEWED"


def _load_domain(
    contract: ElectricalAnalysisContract, domain_id: str
) -> tuple[PcbReturnPathsAnalysis, PcbReturnDomainRequirement]:
    spec = contract.pcb_return_paths
    if spec.mode != "required":
        raise TypeError("Electrical receipt has no authored PCB return-path requirements")
    domain = next((item for item in spec.domains if item.id == domain_id), None)
    if domain is None:
        raise ValueError(f"Unknown authored PCB return domain {domain_id!r}")
    if len(domain.endpoints) > MAX_DOMAIN_ENDPOINTS:
        raise ValueError("Selected return domain has too many authored endpoints")
    return spec, domain


def build_pcb_return_path_view(
    root: Path,
    receipt: Path,
    domain_id: str,
    output: Path | None = None,
    *,
    config_override: ProjectConfig | None = None,
) -> PcbReturnPathViewReport:
    """Render one exact authored return domain with source-bound native copper."""
    root = root.resolve()
    evidence = load_electrical_view_evidence(root, receipt)
    spec, domain = _load_domain(evidence.contract, domain_id)
    native = load_pcb_connectivity_evidence(evidence, config_override)
    snapshot = native.snapshot
    copper_components = (
        None
        if snapshot is None
        else copper_components_for_pads(snapshot, (endpoint.pad for endpoint in domain.endpoints))
    )
    endpoints = _endpoints(domain, snapshot, copper_components)
    check_status: Literal["PASS", "FAIL", "UNREVIEWED"] = "UNREVIEWED"
    checks: tuple[ElectricalCheck, ...] = ()
    if snapshot is not None:
        checks = pcb_return_path_checks(
            spec,
            snapshot,
            board_sha256=snapshot.board_sha256,
            kicad_version=snapshot.kicad_version,
            image=snapshot.image,
            probe_sha256=snapshot.probe_sha256,
        )
        check = _check_by_id(checks, f"pcb-return-paths/{domain.id}/connectivity")
        check_status = _check_status(check)
    if native.native_status == "CURRENT":
        status = check_status
    elif native.native_status in {"STALE", "UNKNOWN", "UNAVAILABLE"}:
        status = native.native_status
    else:
        status = "UNREVIEWED"
    bonds: list[ReturnPathBond] = []
    for bond in domain.bonds:
        check = _check_by_id(checks, f"pcb-return-paths/{domain.id}/bond/{bond.reference}")
        bonds.append(
            ReturnPathBond(
                reference=bond.reference,
                footprint=bond.footprint,
                pad_groups=bond.pad_groups,
                status=_check_status(check),
                detail=None if check is None else check.detail,
            )
        )
    issues = (*native.issues, *(check.detail for check in checks if check.status == "FAIL"))
    with staged_source_bound_receipt(
        evidence,
        evidence.analysis.project_id,
        output
        or Path("build/pcb-return-path-view")
        / f"{evidence.analysis.project_id}-{domain.id}-{uuid4().hex[:12]}",
    ) as publication:
        report = PcbReturnPathViewReport(
            project_id=evidence.analysis.project_id,
            domain_id=domain.id,
            basis=domain.basis,
            topology=domain.topology,
            status=status,
            connectivity_status=check_status,
            source_status=evidence.source_status,
            native_status=native.native_status,
            source_receipt=evidence.report_path.relative_to(root).as_posix(),
            source_report_sha256=evidence.report_sha256,
            requirements_sha256=evidence.requirements_sha256,
            snapshot_sha256=native.snapshot_sha256,
            native_command_sha256=native.native_command_sha256,
            board_sha256=None if snapshot is None else snapshot.board_sha256,
            probe_sha256=native.probe_sha256,
            endpoints=endpoints,
            bonds=tuple(bonds),
            components=() if copper_components is None else copper_components.components,
            issues=issues,
            output_directory=str(publication.output_directory),
        )
        page_path = publication.staging_directory / "index.html"
        page_path.write_text(render_pcb_return_path_view(report), encoding="utf-8")
        report = report.model_copy(
            update={
                "artifacts_sha256": freeze_path_digest_inventory({"index.html": digest(page_path)})
            }
        )
        write_model(publication.staging_directory / "pcb-return-path-view.json", report)
        if (
            native.snapshot_path is not None
            and digest(native.snapshot_path) != native.snapshot_sha256
        ):
            raise ValueError("PCB connectivity snapshot changed during view creation")
        if (
            native.probe_path is not None
            and digest(native.probe_path)
            != evidence.analysis.artifacts_sha256["pcb-connectivity/native_pcb_probe.py"]
        ):
            raise ValueError("Native PCB probe changed during view creation")
        if (
            native.command_path is not None
            and digest(native.command_path) != native.native_command_sha256
        ):
            raise ValueError("Native PCB command changed during view creation")
        return report
