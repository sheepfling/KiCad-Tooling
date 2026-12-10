"""Typed REVIEW findings from exported copper and IPC-D-356 comparison."""

from __future__ import annotations

from dataclasses import dataclass
from typing import Literal

from .project_configuration_identity_models import ProjectConfigurationIdentity

PcbGerberX2FindingCode = Literal[
    "pcb.export_connectivity.open",
    "pcb.export_connectivity.short",
    "pcb.export_connectivity.possible_short",
    "pcb.export_connectivity.via_drill_missing",
    "pcb.export_connectivity.contact_missing_copper",
    "pcb.export_connectivity.contact_net_mismatch",
    "pcb.export_connectivity.return_endpoint_missing",
    "pcb.export_connectivity.return_endpoint_net_mismatch",
    "pcb.export_connectivity.return_domain_open",
    "pcb.export_connectivity.pin_relationship_mismatch",
    "pcb.export_connectivity.uncontacted_copper",
    "pcb.export_connectivity.no_d356_contact",
]


@dataclass(frozen=True, slots=True)
class PcbGerberX2TopologyFinding:
    """One deterministic candidate that needs an electrical reviewer."""

    code: PcbGerberX2FindingCode
    severity: Literal["REVIEW"]
    summary: str
    nets: tuple[str, ...]
    layers: tuple[str, ...]
    contacts: tuple[str, ...]
    evidence_sha256: tuple[str, ...]


@dataclass(frozen=True, slots=True)
class PcbGerberX2TopologyResult:
    """Source artifact digests and stable findings for one verified export."""

    source_commit: str
    project_configuration_identity: ProjectConfigurationIdentity
    kicad_version: str
    image: str
    gerbonara_version: str
    geometry_version: str
    source_sha256s: tuple[str, ...]
    findings: tuple[PcbGerberX2TopologyFinding, ...]
