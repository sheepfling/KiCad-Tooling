"""Source-bound evidence for SPI clock/select label mismatches."""

from __future__ import annotations

from dataclasses import dataclass
from typing import Literal

from .design_lint_types import Candidate, CandidateEvidenceProjection
from .netlist_contract_models import NetlistContract
from .spi_participants import spi_signal_role_and_channel
from .spi_role_assignments import (
    SpiRoleAssignmentGroup,
    SpiRolePinAssignment,
    spi_role_assignment_groups,
)

SPI_CLOCK_SELECT_LABEL_RULE_ID = "bus.spi_clock_select_label_mismatch"
SpiClockSelectRole = Literal["clock", "chip_select"]


@dataclass(frozen=True, slots=True)
class SpiClockSelectLabelMismatchEvidence:
    """One current fitted SPI role pin assigned to a net with an opposite role label."""

    observed: NetlistContract
    group: SpiRoleAssignmentGroup
    pin: SpiRolePinAssignment
    pin_role: SpiClockSelectRole
    net: str
    net_role: SpiClockSelectRole
    net_channel: str

    def __post_init__(self) -> None:
        matches = tuple(
            current
            for current in spi_role_assignment_groups(self.observed)
            if current.reference.casefold() == self.group.reference.casefold()
            and current.channel == self.group.channel
        )
        if len(matches) != 1 or matches[0] != self.group:
            raise ValueError("SPI label evidence must match one current assignment group")

        role_pins = (*self.group.roles.get("clock", ()), *self.group.roles.get("chip_select", ()))
        if any(not item.in_component_inventory for item in role_pins):
            raise ValueError("SPI label evidence requires a complete current role-pin inventory")
        if self.pin not in self.group.roles.get(self.pin_role, ()):
            raise ValueError("SPI label evidence pin must match its current native role")
        if len(self.pin.nets) != 1 or self.pin.nets[0] != self.net:
            raise ValueError("SPI label evidence must match one exact current net assignment")

        identity = spi_signal_role_and_channel(self.net)
        if identity != (self.net_role, self.net_channel):
            raise ValueError("SPI label evidence must match its parsed net role and channel")
        expected_role: SpiClockSelectRole = "chip_select" if self.pin_role == "clock" else "clock"
        if self.net_role != expected_role:
            raise ValueError("SPI label evidence requires opposite native and label roles")


def project_spi_clock_select_label_evidence(
    source: SpiClockSelectLabelMismatchEvidence,
) -> CandidateEvidenceProjection:
    """Project the retained SPI role source into the stable report fields."""
    return CandidateEvidenceProjection(
        rule_id=SPI_CLOCK_SELECT_LABEL_RULE_ID,
        evidence={
            "reference": (source.group.reference,),
            "pin": (source.pin.pin,),
            "pin_function": (source.pin.function,),
            "pin_role": (source.pin_role,),
            "pin_channel": (source.group.channel,),
            "net": (source.net,),
            "net_role": (source.net_role,),
            "net_channel": (source.net_channel,),
        },
    )


@dataclass(frozen=True, slots=True)
class SpiClockSelectLabelMismatchCandidate(Candidate):
    """SPI label review finding retaining the current assignment group."""

    source_evidence: SpiClockSelectLabelMismatchEvidence

    @classmethod
    def from_source_evidence(
        cls,
        source_evidence: SpiClockSelectLabelMismatchEvidence,
        *,
        subject: str,
        message: str,
    ) -> SpiClockSelectLabelMismatchCandidate:
        projection = project_spi_clock_select_label_evidence(source_evidence)
        return cls(
            rule_id=projection.rule_id,
            subject=subject,
            message=message,
            evidence=projection.evidence,
            source_evidence=source_evidence,
        )

    def __post_init__(self) -> None:
        Candidate.__post_init__(self)
        projection = project_spi_clock_select_label_evidence(self.source_evidence)
        if self.rule_id != projection.rule_id or self.evidence != projection.evidence:
            raise ValueError("SPI label candidate must match its typed source projection")
