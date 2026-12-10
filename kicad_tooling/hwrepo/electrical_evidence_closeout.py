"""Recheck retained electrical evidence identities after report replay."""

from __future__ import annotations

from pathlib import Path

from .electrical import bind_electrical_inputs
from .electrical_artifact_access import verify_electrical_artifact_inventory
from .electrical_evidence_admission import ElectricalEvidenceAdmission
from .evidence import evidence_path
from .native_netlist_evidence import native_netlist_evidence_matches
from .native_netlist_evidence_models import NativeNetlistEvidenceIdentity
from .release_contract_models import EvidenceFile


def verify_retained_electrical_source_identities(
    *,
    root: Path,
    native_reference: EvidenceFile,
    admission: ElectricalEvidenceAdmission,
    native_netlist_identity: NativeNetlistEvidenceIdentity | None,
) -> None:
    """Recheck the captured configuration, native export, and authored inputs."""
    admission.configuration_sources.require_current(
        root, label="Retained electrical evidence configuration"
    )
    if native_netlist_identity is not None and not native_netlist_evidence_matches(
        evidence_path(root, native_reference), native_netlist_identity
    ):
        raise ValueError("Native netlist evidence changed during electrical verification")
    bind_electrical_inputs(
        root,
        admission.config,
        admission.contract,
        admission.report_receipt.report.input_sha256,
    )


def verify_retained_electrical_evidence_closeout(
    *,
    root: Path,
    report_reference: EvidenceFile,
    native_reference: EvidenceFile,
    admission: ElectricalEvidenceAdmission,
    native_netlist_identity: NativeNetlistEvidenceIdentity | None,
) -> None:
    """Recheck report, configuration, netlist and artifact identities after replay."""
    report = admission.report_receipt.report
    artifact_directory = admission.report_receipt.path.parent
    verify_retained_electrical_source_identities(
        root=root,
        native_reference=native_reference,
        admission=admission,
        native_netlist_identity=native_netlist_identity,
    )
    verify_electrical_artifact_inventory(artifact_directory, report)
    verify_retained_electrical_source_identities(
        root=root,
        native_reference=native_reference,
        admission=admission,
        native_netlist_identity=native_netlist_identity,
    )
    evidence_path(root, report_reference)
