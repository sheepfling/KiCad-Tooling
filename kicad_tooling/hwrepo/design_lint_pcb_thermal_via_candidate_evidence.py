"""Typed source evidence and projection for PCB thermal-pad via findings."""

from __future__ import annotations

from dataclasses import dataclass

from .design_lint_rule_types import DesignLintRuleId
from .design_lint_types import Candidate, CandidateEvidenceProjection
from .pcb_thermal_via_models import (
    PcbThermalViaCoverageEntry,
    PcbThermalViaCoverageReport,
    PcbThermalViaMeasurement,
)

RULE_ID: DesignLintRuleId = "pcb.thermal_via_coverage"


@dataclass(frozen=True, slots=True)
class PcbThermalViaFindingEvidence:
    """One authored pad screen and its source-bound native PCB report."""

    report: PcbThermalViaCoverageReport
    entry: PcbThermalViaCoverageEntry

    def __post_init__(self) -> None:
        if self.report.status not in {"COMPLETE", "INCOMPLETE"}:
            raise ValueError("Thermal-via finding evidence requires scanned coverage")
        if self.entry not in self.report.entries:
            raise ValueError("Thermal-via finding must belong to the source report")
        if self.entry.status == "COMPLETE":
            raise ValueError("Complete thermal-via coverage emits no finding")


def _measurement_text(item: PcbThermalViaMeasurement) -> str:
    """Render one typed native via measurement without losing pad-shape results."""
    measurement = item
    return (
        f"{measurement.via_id}: {measurement.start_layer} to {measurement.end_layer}; "
        f"multiplicity {measurement.multiplicity}; distance squared "
        f"{measurement.center_distance_squared_nm2} nm^2; "
        f"within radius={'yes' if measurement.within_authored_radius else 'no'}; "
        f"connected to pad component={'yes' if measurement.connected_to_pad_component else 'no'}; "
        "center inside pad copper="
        f"{_evidence_state(measurement.center_inside_pad_copper)}; "
        "full copper diameter inside pad copper="
        f"{_evidence_state(measurement.copper_fully_contained_in_pad_copper)}"
    )


def _evidence_state(value: bool | None) -> str:
    return "yes" if value is True else "no" if value is False else "unavailable"


def project_pcb_thermal_via_evidence(
    source: PcbThermalViaFindingEvidence,
) -> CandidateEvidenceProjection:
    """Retain exact via identities, connectivity, distances, and pad-copper geometry."""
    entry = source.entry
    measurements = tuple(_measurement_text(item) for item in entry.measurements)
    required = tuple(
        f"{item.start_layer} to {item.end_layer}: minimum {item.minimum_vias}; "
        f"center-inside minimum {item.minimum_vias_inside_pad_copper or 'not authored'}; "
        "full-copper-containment minimum "
        f"{item.minimum_vias_fully_contained_in_pad_copper or 'not authored'}"
        for item in entry.required_layer_spans
    )
    return CandidateEvidenceProjection(
        rule_id=RULE_ID,
        evidence={
            "pad": (entry.pad,),
            "expected_footprint": (entry.expected_footprint,),
            "observed_footprint": (entry.observed_footprint or "unavailable",),
            "expected_net": (entry.expected_net,),
            "observed_net": (entry.observed_net or "unavailable",),
            "maximum_center_distance_um": (str(entry.maximum_center_distance_um),),
            "required_layer_spans": required,
            "native_vias": measurements,
            "issues": entry.issues,
            "basis": (entry.basis,),
            "metric_limit": (
                (
                    "Exact native connectivity, layer transitions, center distance, and authored "
                    "pad-copper geometry only; no fabrication tolerance or thermal adequacy is inferred."
                ),
            ),
        },
    )


@dataclass(frozen=True, slots=True)
class PcbThermalViaCandidate(Candidate):
    """Thermal-pad via coverage finding retaining its complete native report."""

    source_evidence: PcbThermalViaFindingEvidence

    @classmethod
    def from_source_evidence(
        cls,
        source_evidence: PcbThermalViaFindingEvidence,
        *,
        subject: str,
        message: str,
    ) -> PcbThermalViaCandidate:
        projection = project_pcb_thermal_via_evidence(source_evidence)
        return cls(
            rule_id=projection.rule_id,
            subject=subject,
            message=message,
            evidence=projection.evidence,
            source_evidence=source_evidence,
        )

    def __post_init__(self) -> None:
        Candidate.__post_init__(self)
        projection = project_pcb_thermal_via_evidence(self.source_evidence)
        if self.rule_id != projection.rule_id or self.evidence != projection.evidence:
            raise ValueError("Thermal-via evidence must match its source projection")
