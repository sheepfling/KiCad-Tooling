"""Join authored harness terminals to exact, current native PCB pad observations."""

from __future__ import annotations

from collections.abc import Mapping, Sequence
from collections.abc import Set as AbstractSet
from dataclasses import dataclass
from pathlib import Path
from typing import Literal

from .electrical import selected_config
from .electrical_charts import source_receipt
from .electrical_view_evidence import ElectricalViewEvidence, load_electrical_view_evidence
from .pcb_connectivity_evidence import load_pcb_connectivity_evidence
from .pcb_connectivity_snapshot import PcbConnectivitySnapshot
from .pcb_connectivity_status import PcbConnectivityEvidenceStatus
from .product_harness_endpoint_join import resolve_product_harness_endpoint
from .product_harness_observation_models import (
    ProductHarnessEndpointObservation,
    ProductHarnessProjectEvidence,
)
from .product_models import ProductRecord, Variant
from .product_visual_models import ProductProjectIdentity, ProductVisualInstance
from .project_configuration_sources import ProjectConfigurationSelection
from .project_models import ProjectConfig, ProjectKind, ProjectRegistry

MAX_HARNESS_ENDPOINTS = 2_000


@dataclass(frozen=True, slots=True)
class _ReceiptContext:
    evidence: ElectricalViewEvidence
    config: ProjectConfig
    snapshot_sha256: str | None
    native_status: PcbConnectivityEvidenceStatus | None
    check_snapshot: bool = True


@dataclass(frozen=True, slots=True)
class ProductHarnessObservationCapture:
    """Typed observations plus inputs that must be rechecked before publication."""

    projects: tuple[ProductHarnessProjectEvidence, ...]
    endpoints: tuple[ProductHarnessEndpointObservation, ...]
    observation_status: Literal["NOT_REQUESTED", "CURRENT", "REVIEW"]
    observed_board_endpoints: bool
    _contexts: tuple[_ReceiptContext, ...]

    def verify(self) -> None:
        """Reject receipt, source, snapshot, command, or probe changes during export."""
        for context in self._contexts:
            context.evidence.verify()
            if not context.check_snapshot:
                continue
            current = load_pcb_connectivity_evidence(context.evidence, context.config)
            if (
                current.snapshot_sha256 != context.snapshot_sha256
                or current.native_status != context.native_status
            ):
                raise ValueError(
                    "Selected PCB connectivity evidence changed during product view export"
                )


def _project_evidence(
    root: Path,
    project_id: str,
    identity: ProductProjectIdentity | None,
    receipt_path: Path | None,
    project_configuration_selection: ProjectConfigurationSelection | None,
) -> tuple[
    ProductHarnessProjectEvidence,
    _ReceiptContext | None,
    PcbConnectivitySnapshot | None,
]:
    if identity is None or identity.status == "MISSING":
        return (
            ProductHarnessProjectEvidence(
                project_id=project_id,
                status="MISSING_PROJECT",
                issue="Project is absent from the configured discovery catalog.",
            ),
            None,
            None,
        )
    if identity.status == "UNAVAILABLE":
        return (
            ProductHarnessProjectEvidence(
                project_id=project_id,
                status="UNAVAILABLE",
                issue=identity.issue or "Project source identity is unavailable.",
            ),
            None,
            None,
        )
    try:
        if project_configuration_selection is None:
            config = selected_config(root, project_id)
        else:
            configuration_sources = project_configuration_selection.project(project_id)
            if configuration_sources is None:
                raise ValueError(
                    "Project configuration is missing from the captured product selection."
                )
            config = configuration_sources.config
    except (OSError, ValueError) as exc:
        return (
            ProductHarnessProjectEvidence(
                project_id=project_id,
                status="UNAVAILABLE",
                issue=str(exc),
            ),
            None,
            None,
        )
    if config.kind not in {ProjectKind.PCB, ProjectKind.PCB_ONLY}:
        return (
            ProductHarnessProjectEvidence(
                project_id=project_id,
                status="NOT_BOARD_PROJECT",
                issue="Observed pad and net joins require a PCB project.",
            ),
            None,
            None,
        )
    if receipt_path is None:
        return (
            ProductHarnessProjectEvidence(
                project_id=project_id,
                status="NOT_PROVIDED",
                issue="Select an explicit retained electrical receipt to inspect board endpoints.",
            ),
            None,
            None,
        )

    receipt = source_receipt(root, receipt_path)
    report_path = receipt / "electrical.json"
    relative_report = report_path.relative_to(root).as_posix()
    evidence = load_electrical_view_evidence(root, receipt)
    report_sha256 = evidence.report_sha256
    if evidence.analysis.project_id != project_id:
        record = ProductHarnessProjectEvidence(
            project_id=project_id,
            status="PROJECT_MISMATCH",
            electrical_report_path=relative_report,
            electrical_report_sha256=report_sha256,
            analysis_status=evidence.analysis.status,
            issue=f"Selected receipt belongs to {evidence.analysis.project_id}.",
        )
        return (
            record,
            _ReceiptContext(evidence, config, None, None, False),
            None,
        )

    if evidence.source_status != "CURRENT":
        status = evidence.source_status
        return (
            ProductHarnessProjectEvidence(
                project_id=project_id,
                status=status,
                electrical_report_path=relative_report,
                electrical_report_sha256=report_sha256,
                analysis_status=evidence.analysis.status,
                issue=f"Selected receipt source status is {status}.",
            ),
            _ReceiptContext(evidence, config, None, None, False),
            None,
        )

    snapshot_input = load_pcb_connectivity_evidence(evidence, config)
    snapshot_path = (
        None
        if snapshot_input.snapshot_path is None
        else snapshot_input.snapshot_path.relative_to(root).as_posix()
    )
    status = snapshot_input.native_status
    if status == "CURRENT" and snapshot_input.snapshot is not None:
        project_status: Literal[
            "CURRENT",
            "NOT_PROVIDED",
            "NOT_BOARD_PROJECT",
            "MISSING_PROJECT",
            "STALE",
            "UNKNOWN",
            "UNAVAILABLE",
            "UNREVIEWED",
            "PROJECT_MISMATCH",
        ] = "CURRENT"
    elif status in {"STALE", "UNKNOWN", "UNAVAILABLE", "UNREVIEWED"}:
        project_status = status
    else:
        project_status = "UNREVIEWED"
    issue = None if project_status == "CURRENT" else "; ".join(snapshot_input.issues)
    record = ProductHarnessProjectEvidence(
        project_id=project_id,
        status=project_status,
        electrical_report_path=relative_report,
        electrical_report_sha256=report_sha256,
        pcb_snapshot_path=snapshot_path,
        pcb_snapshot_sha256=snapshot_input.snapshot_sha256,
        native_command_sha256=snapshot_input.native_command_sha256,
        probe_sha256=snapshot_input.probe_sha256,
        analysis_status=evidence.analysis.status,
        issue=issue,
    )
    return (
        record,
        _ReceiptContext(
            evidence,
            config,
            snapshot_input.snapshot_sha256,
            snapshot_input.native_status,
        ),
        snapshot_input.snapshot if project_status == "CURRENT" else None,
    )


def build_product_harness_observations(
    root: Path,
    product: ProductRecord,
    variant: Variant,
    instances: Sequence[ProductVisualInstance],
    project_identities: Sequence[ProductProjectIdentity],
    project_ids: AbstractSet[str],
    registry: ProjectRegistry,
    receipts: Mapping[str, Path] | None = None,
    *,
    project_configuration_selection: ProjectConfigurationSelection | None = None,
) -> ProductHarnessObservationCapture:
    """Resolve selected harness endpoints against only explicitly selected current receipts."""
    selected_receipts = {} if receipts is None else dict(receipts)
    unknown = set(selected_receipts) - project_ids
    if unknown:
        raise ValueError(
            f"Electrical receipts name projects outside this product: {sorted(unknown)}"
        )
    if len(selected_receipts) > 100:
        raise ValueError("Select no more than 100 project electrical receipts")

    by_identity = {item.project_id: item for item in project_identities}
    project_records: list[ProductHarnessProjectEvidence] = []
    contexts: list[_ReceiptContext] = []
    snapshots: dict[str, PcbConnectivitySnapshot] = {}
    project_map = {item.id for item in registry.projects}
    if project_configuration_selection is not None:
        project_configuration_selection.require_contains_scope(
            tuple(sorted(project_ids & project_map)),
            label="Product harness observation",
        )
        project_configuration_selection.require_current(
            root,
            label="Product harness project configuration",
        )
    for project_id in sorted(project_ids):
        identity = by_identity.get(project_id)
        if identity is None and project_id not in project_map:
            identity = ProductProjectIdentity(
                project_id=project_id,
                status="MISSING",
                issue="Project is absent from the configured discovery catalog.",
            )
        record, context, snapshot = _project_evidence(
            root,
            project_id,
            identity,
            selected_receipts.get(project_id),
            project_configuration_selection,
        )
        project_records.append(record)
        if context is not None:
            contexts.append(context)
        if snapshot is not None:
            snapshots[project_id] = snapshot

    terminals = {item.id: item for item in product.terminals}
    evidence_by_project = {item.project_id: item for item in project_records}
    endpoints: list[ProductHarnessEndpointObservation] = []
    for connection in sorted(product.connections, key=lambda item: item.id):
        if (
            connection.kind.value != "electrical"
            or connection.harness is None
            or variant.id not in connection.variants
        ):
            continue
        endpoints.extend(
            (
                resolve_product_harness_endpoint(
                    harness_id=connection.harness,
                    connection_id=connection.id,
                    side="from",
                    terminal_id=connection.from_terminal,
                    terminal=terminals.get(connection.from_terminal),
                    instances=instances,
                    project_evidence=evidence_by_project,
                    snapshots=snapshots,
                ),
                resolve_product_harness_endpoint(
                    harness_id=connection.harness,
                    connection_id=connection.id,
                    side="to",
                    terminal_id=connection.to_terminal,
                    terminal=terminals.get(connection.to_terminal),
                    instances=instances,
                    project_evidence=evidence_by_project,
                    snapshots=snapshots,
                ),
            )
        )
        if len(endpoints) > MAX_HARNESS_ENDPOINTS:
            raise ValueError("Product harness contains too many selected electrical endpoints")

    board_evidence = [item for item in project_records if item.status != "NOT_BOARD_PROJECT"]
    observed = any(item.status in {"OBSERVED", "NO_NET"} for item in endpoints)
    requested = bool(selected_receipts)
    overall: Literal["NOT_REQUESTED", "CURRENT", "REVIEW"] = (
        "NOT_REQUESTED"
        if not requested
        else "CURRENT"
        if board_evidence and all(item.status == "CURRENT" for item in board_evidence)
        else "REVIEW"
    )
    return ProductHarnessObservationCapture(
        projects=tuple(project_records),
        endpoints=tuple(endpoints),
        observation_status=overall,
        observed_board_endpoints=observed,
        _contexts=tuple(contexts),
    )
