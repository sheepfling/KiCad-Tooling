"""Source-bound evidence for net-class assignments absent from the schematic."""

from dataclasses import dataclass, field
from typing import Literal

from .design_lint_connectivity_snapshot import capture_connectivity_snapshot
from .design_lint_connectivity_snapshot_models import DesignLintConnectivitySnapshot
from .design_lint_pcb_settings_candidate import validate_pcb_settings_candidate
from .design_lint_types import Candidate, CandidateEvidenceProjection
from .netlist_contract_models import NetlistContract
from .pcb_drc_project_settings import SourceBoundPcbDrcProjectSettings
from .pcb_netclass_net_inventory import NetclassUnobservedNet, unobserved_netclass_nets

RULE_ID: Literal["pcb.netclass_assignment_net_unobserved"] = (
    "pcb.netclass_assignment_net_unobserved"
)


@dataclass(frozen=True, slots=True)
class NetclassNetScan:
    source: SourceBoundPcbDrcProjectSettings
    observed: NetlistContract
    snapshot: DesignLintConnectivitySnapshot
    missing: frozenset[NetclassUnobservedNet] = field(init=False)

    def __post_init__(self) -> None:
        if self.source.kicad_version not in {"10.0.0", "10.0.5"}:
            raise ValueError("Net-class net evidence requires a reviewed KiCad version")
        if (
            self.snapshot.coverage != "COMPLETE"
            or self.snapshot.kicad_version != self.source.kicad_version
            or self.snapshot.source_hashes.get(self.source.project_path)
            != self.source.source_sha256
        ):
            raise ValueError("Net-class net evidence requires a matching complete native snapshot")
        if not self.observed.components or not self.observed.nets:
            raise ValueError("Net-class net evidence requires a nonempty native inventory")
        reproduced = capture_connectivity_snapshot(
            self.snapshot.project_id,
            self.observed,
            self.snapshot.source_hashes,
            self.snapshot.netlist_sha256,
            self.snapshot.kicad_version,
            self.snapshot.toolchain_image,
        )
        if reproduced != self.snapshot:
            raise ValueError("Net-class net inventory differs from its native snapshot")
        object.__setattr__(
            self,
            "missing",
            frozenset(unobserved_netclass_nets(self.source.document, self.observed)),
        )


@dataclass(frozen=True, slots=True)
class NetclassNetEvidence:
    scan: NetclassNetScan
    assignment: NetclassUnobservedNet

    def __post_init__(self) -> None:
        if self.assignment not in self.scan.missing:
            raise ValueError("Net-class assignment must match source evidence")


def _projection(source: NetclassNetEvidence) -> CandidateEvidenceProjection:
    project = source.scan.source
    return CandidateEvidenceProjection(
        rule_id=RULE_ID,
        evidence={
            "source_path": (project.project_path,),
            "source_sha256": (project.source_sha256,),
            "kicad_version": (project.kicad_version,),
            "netlist_sha256": (source.scan.snapshot.netlist_sha256,),
            "net": (source.assignment.net,),
            "classes": source.assignment.classes,
        },
    )


def _subject(source: NetclassNetEvidence) -> str:
    return f"{source.scan.source.project_path}#netclass assignment {source.assignment.net!r}"


def _message(source: NetclassNetEvidence) -> str:
    return (
        f"Explicit net-class assignment {source.assignment.net!r} is absent from the native "
        "schematic net inventory. Review whether it is stale, renamed, or intentionally PCB-only."
    )


@dataclass(frozen=True, slots=True)
class NetclassNetCandidate(Candidate):
    source_evidence: NetclassNetEvidence

    @classmethod
    def from_source(cls, source: NetclassNetEvidence) -> "NetclassNetCandidate":
        projection = _projection(source)
        return cls(
            projection.rule_id, _subject(source), _message(source), projection.evidence, source
        )

    def __post_init__(self) -> None:
        source = self.source_evidence
        validate_pcb_settings_candidate(
            self, _projection(source), _subject(source), _message(source)
        )
