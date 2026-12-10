"""Load checked electrical analysis inputs for offline relationship views."""

from __future__ import annotations

from dataclasses import dataclass
from pathlib import Path, PurePosixPath
from typing import Literal

from .contract_coach_models import ContractCoachReport
from .electrical import selected_config
from .electrical_analysis_contract_models import ElectricalAnalysisContract
from .electrical_artifact_access import (
    checked_artifact,
    checked_artifact_digest,
    read_electrical_artifact_model,
    require_electrical_report_directory,
    source_receipt,
)
from .electrical_report_models import ElectricalAnalysisReport
from .evidence import digest
from .netlist_contract_models import NetlistContract
from .project_source_hashes import hash_project_sources as hashes
from .report_receipt_access import read_report_receipt
from .source_state_models import SourceHashInventory


@dataclass(frozen=True)
class ElectricalViewEvidence:
    root: Path
    directory: Path
    report_path: Path
    analysis: ElectricalAnalysisReport
    report_sha256: str
    requirements_path: Path
    requirements_sha256: str
    contract: ElectricalAnalysisContract
    observed: NetlistContract | None
    observed_sha256: str | None
    native_sha256: str | None
    source_status: Literal["CURRENT", "STALE", "UNKNOWN", "UNAVAILABLE"]
    current_source_sha256: SourceHashInventory | None

    def verify(self) -> None:
        """Reject changes between input selection and receipt publication."""
        if digest(self.report_path) != self.report_sha256:
            raise ValueError("Electrical analysis report changed during view creation")
        checked_artifact(self.directory, self.analysis, "requirements.json")
        if self.observed_sha256 is not None:
            checked_artifact(self.directory, self.analysis, "netlist-evidence.json")
        if self.native_sha256 is not None:
            checked_artifact(self.directory, self.analysis, "netlist.xml")
        if self.current_source_sha256 is not None:
            try:
                current = hashes(
                    self.root, selected_config(self.root, self.analysis.project_id).source_roots
                )
            except (OSError, ValueError) as exc:
                raise ValueError("Project source became unavailable during view creation") from exc
            if dict(current) != self.current_source_sha256:
                raise ValueError("Project source changed during view creation")


def load_electrical_view_evidence(root: Path, receipt: Path) -> ElectricalViewEvidence:
    """Read authored requirements and an optional hash-bound native netlist."""
    root = root.resolve()
    source = source_receipt(root, receipt)
    report_path = source / "electrical.json"
    loaded_report = read_report_receipt(report_path, ElectricalAnalysisReport)
    analysis = loaded_report.report
    report_hash = loaded_report.sha256
    require_electrical_report_directory(root, source, analysis)
    requirements = read_electrical_artifact_model(
        source, analysis, "requirements.json", ElectricalAnalysisContract
    )
    contract = requirements.model
    if contract.project_id != analysis.project_id:
        raise ValueError("Analysis and requirements project IDs differ")
    recorded_source: SourceHashInventory = (
        dict(analysis.source.files_sha256) if analysis.source is not None else {}
    )
    source_status: Literal["CURRENT", "STALE", "UNKNOWN", "UNAVAILABLE"] = "UNKNOWN"
    current_source_hashes: SourceHashInventory | None = None
    if recorded_source:
        try:
            config = selected_config(root, analysis.project_id)
            source_roots = tuple(PurePosixPath(item) for item in config.source_roots)
            current_source = hashes(root, config.source_roots)
        except (OSError, ValueError):
            source_status = "UNAVAILABLE"
        else:
            recorded_project_source = {
                path: sha256
                for path, sha256 in recorded_source.items()
                if any(PurePosixPath(path).is_relative_to(source_root) for source_root in source_roots)
            }
            source_status = (
                "CURRENT"
                if dict(current_source) == recorded_project_source
                else "STALE"
            )
            current_source_hashes = dict(current_source)
    observed: NetlistContract | None = None
    observed_hash: str | None = None
    native_hash: str | None = None
    if "netlist-evidence.json" in analysis.artifacts_sha256:
        coach_source = read_electrical_artifact_model(
            source, analysis, "netlist-evidence.json", ContractCoachReport
        )
        coach = coach_source.model
        if coach.project_id != analysis.project_id:
            raise ValueError("Observed netlist evidence belongs to another project")
        observed_hash = coach_source.sha256
        if coach.status == "READY_FOR_REVIEW" and coach.observed is not None:
            native_hash = checked_artifact_digest(source, analysis, "netlist.xml")
            if coach.netlist_sha256 != native_hash:
                raise ValueError("Observed netlist digest differs from retained native artifact")
            observed = coach.observed
    return ElectricalViewEvidence(
        root=root,
        directory=source,
        report_path=report_path,
        analysis=analysis,
        report_sha256=report_hash,
        requirements_path=requirements.path,
        requirements_sha256=requirements.sha256,
        contract=contract,
        observed=observed,
        observed_sha256=observed_hash,
        native_sha256=native_hash,
        source_status=source_status,
        current_source_sha256=current_source_hashes,
    )
