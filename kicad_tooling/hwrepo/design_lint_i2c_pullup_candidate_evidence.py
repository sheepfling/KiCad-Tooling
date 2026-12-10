"""Typed source evidence and the stable report projection for I2C pull-up candidates."""

from __future__ import annotations

from dataclasses import dataclass
from typing import TypeAlias

from .design_lint_types import Candidate, CandidateEvidenceProjection
from .i2c_pullup_heuristics import (
    I2cLowEquivalentResistanceObservation,
    I2cMultiplePullupRailFamilies,
    I2cPullupGap,
)
from .i2c_pullup_voltage_models import I2cPullupVoltageCoverageEntry

I2cPullupCandidateEvidence: TypeAlias = (
    I2cPullupGap
    | I2cLowEquivalentResistanceObservation
    | I2cMultiplePullupRailFamilies
    | I2cPullupVoltageCoverageEntry
)

I2cPullupEvidenceProjection = CandidateEvidenceProjection


def project_i2c_pullup_evidence(
    source: I2cPullupCandidateEvidence,
) -> I2cPullupEvidenceProjection:
    """Keep source records authoritative and centralize their legacy wire mapping."""
    if isinstance(source, I2cPullupGap):
        return I2cPullupEvidenceProjection(
            rule_id="bus.i2c_missing_pullup",
            evidence={
                "SDA": (source.sda_net,),
                "SCL": (source.scl_net,),
                "pins": (*source.sda_pins, *source.scl_pins),
                "missing_pullups": source.missing_lines,
            },
        )
    if isinstance(source, I2cLowEquivalentResistanceObservation):
        return I2cPullupEvidenceProjection(
            rule_id="bus.i2c_low_equivalent_resistance",
            evidence={
                "SDA": (source.sda_net,),
                "SCL": (source.scl_net,),
                "lines": tuple(item.line for item in source.lines),
                "pins": (*source.sda_pins, *source.scl_pins),
                "equivalent_ohms": tuple(
                    f"{item.line}={item.equivalent_resistance_ohms:.6g}Ω" for item in source.lines
                ),
                "pullup_resistors": tuple(
                    f"{' + '.join(path.references)}={path.resistance_ohms:.6g}Ω to {path.rail_net}"
                    for line in source.lines
                    for path in line.pullup_paths
                ),
            },
        )
    if isinstance(source, I2cMultiplePullupRailFamilies):
        return I2cPullupEvidenceProjection(
            rule_id="bus.i2c_multiple_pullup_rail_families",
            evidence={
                "SDA": (source.sda_net,),
                "SCL": (source.scl_net,),
                "pins": source.pins,
                "rail_families": source.rail_families,
                "pullup_paths": source.pullup_paths,
            },
        )
    if source.status != "OPEN":
        raise ValueError("Only open I2C pull-up voltage coverage creates a finding")
    return I2cPullupEvidenceProjection(
        rule_id="bus.i2c_pullup_input_limit_coverage",
        evidence={
            "SDA": (source.sda_net,),
            "SCL": (source.scl_net,),
            "line": (source.line,),
            "signal_net": (source.signal_net,),
            "pullup_rails": source.pullup_rails,
            "endpoint_pins": source.endpoint_pins,
            "covered_input_pins": source.covered_input_pins,
            "missing_input_pins": source.missing_input_pins,
            "issues": source.issues,
        },
    )


@dataclass(frozen=True, slots=True)
class I2cPullupCandidate(Candidate):
    """Candidate that retains typed source evidence beside its stable wire view."""

    source_evidence: I2cPullupCandidateEvidence

    def __post_init__(self) -> None:
        Candidate.__post_init__(self)
        projection = project_i2c_pullup_evidence(self.source_evidence)
        if self.rule_id != projection.rule_id:
            raise ValueError("I2C pull-up candidate rule must match its source evidence")
        if self.evidence != projection.evidence:
            raise ValueError("I2C pull-up finding evidence must match its typed source projection")

    @classmethod
    def from_source_evidence(
        cls,
        *,
        source_evidence: I2cPullupCandidateEvidence,
        subject: str,
        message: str,
    ) -> I2cPullupCandidate:
        """Construct the compatibility evidence only from an owning typed record."""
        projection = project_i2c_pullup_evidence(source_evidence)
        return cls(
            rule_id=projection.rule_id,
            subject=subject,
            message=message,
            evidence=projection.evidence,
            source_evidence=source_evidence,
        )


def i2c_pullup_candidate_from_source_evidence(
    source_evidence: I2cPullupCandidateEvidence,
) -> I2cPullupCandidate:
    """Render the stable finding text from one retained I2C source observation."""
    match source_evidence:
        case I2cPullupGap() as source:
            subject = f"SDA {source.sda_net} / SCL {source.scl_net}"
            message = (
                "This named SDA/SCL pair has no visible 1 kΩ–100 kΩ resistor path to a "
                "named positive rail on "
                f"{', '.join(source.missing_lines)}. Review internal or off-board pull-ups."
            )
        case I2cLowEquivalentResistanceObservation() as source:
            subject = f"SDA {source.sda_net} / SCL {source.scl_net}"
            message = (
                "Recognized fitted pull-ups in parallel have nominal effective resistance "
                "below 1 kΩ on "
                f"{', '.join(item.line for item in source.lines)}. Review the approved bus range, rail, "
                "and sink-current limits; capacitance and timing are not modeled."
            )
        case I2cMultiplePullupRailFamilies() as source:
            subject = f"SDA {source.sda_net} / SCL {source.scl_net}"
            message = (
                "Visible fitted I2C pull-up paths use different recognized positive-rail "
                f"families ({', '.join(source.rail_families)}). Review the bus voltage limits, "
                "pull-up rail, and any level-shifting topology; rail names alone do not "
                "establish voltage compatibility."
            )
        case I2cPullupVoltageCoverageEntry(status="OPEN") as source:
            subject = f"{source.line} {source.signal_net}: input-voltage coverage"
            message = (
                "A visible local pull-up reaches "
                f"{', '.join(source.pullup_rails)}, but the exact project voltage review "
                "is absent, incomplete, or failed its source-bound pull-up/voltage checks. "
                "Review the maximum pull-up rail voltage against each device's approved "
                "input limit; this prompt does not infer voltage compatibility."
            )
        case I2cPullupVoltageCoverageEntry():
            raise ValueError("Only open I2C pull-up voltage coverage creates a finding")
        case _:
            raise TypeError("Unsupported I2C pull-up candidate source evidence")
    return I2cPullupCandidate.from_source_evidence(
        source_evidence=source_evidence,
        subject=subject,
        message=message,
    )
