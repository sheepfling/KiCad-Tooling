"""Typed source evidence for SPI clock/select label contradictions."""

from __future__ import annotations

from dataclasses import dataclass
from typing import Literal

from .design_lint_rule_types import DesignLintRuleId
from .design_lint_types import Candidate, CandidateEvidenceProjection
from .netlist_contract_models import NetlistContract
from .spi_participants import spi_signal_role_and_channel
from .spi_role_assignments import spi_role_assignment_groups

SPI_CLOCK_SELECT_LABEL_MISMATCH_RULE_ID: DesignLintRuleId = "bus.spi_clock_select_label_mismatch"
SpiControlRole = Literal["clock", "chip_select"]


@dataclass(frozen=True, slots=True)
class SpiClockSelectLabelMismatchEvidence:
    """One fitted SPI control pin and its exact opposite-role net assignment."""

    observed: NetlistContract
    reference: str
    pin: str
    pin_function: str
    pin_role: SpiControlRole
    pin_channel: str
    net: str
    net_role: SpiControlRole
    net_channel: str

    def __post_init__(self) -> None:
        references = tuple(
            reference
            for reference in self.observed.components
            if reference.casefold() == self.reference.casefold()
        )
        if len(references) != 1 or references[0] != self.reference:
            raise ValueError("SPI label evidence must preserve one current fitted reference")
        if spi_signal_role_and_channel(self.pin_function) != (
            self.pin_role,
            self.pin_channel,
        ):
            raise ValueError("SPI pin role and channel must match its current native function")
        if spi_signal_role_and_channel(self.net) != (self.net_role, self.net_channel):
            raise ValueError("SPI net role and channel must match its current native label")

        groups = tuple(
            group
            for group in spi_role_assignment_groups(self.observed)
            if group.reference == self.reference and group.channel == self.pin_channel
        )
        if len(groups) != 1:
            raise ValueError("SPI label evidence must match one current role group")
        group = groups[0]
        if any(
            not endpoint.in_component_inventory
            for role in ("clock", "chip_select")
            for endpoint in group.roles.get(role, ())
        ):
            raise ValueError("SPI label evidence requires complete native role-pin inventory")

        assignments = tuple(
            endpoint
            for endpoint in group.roles.get(self.pin_role, ())
            if endpoint.pin.casefold() == self.pin.casefold()
        )
        if (
            len(assignments) != 1
            or assignments[0].pin != self.pin
            or assignments[0].function != self.pin_function
            or assignments[0].nets != (self.net,)
            or not assignments[0].in_component_inventory
        ):
            raise ValueError("SPI label evidence must match one exact current pin assignment")

        if self.pin_role == self.net_role:
            raise ValueError("SPI label evidence requires opposite control roles")
        if self.pin_channel != self.net_channel:
            raise ValueError("SPI label evidence requires the same SPI channel")


def project_spi_clock_select_label_mismatch_evidence(
    source: SpiClockSelectLabelMismatchEvidence,
) -> CandidateEvidenceProjection:
    """Project the source-checked SPI contradiction into stable report fields."""
    return CandidateEvidenceProjection(
        rule_id=SPI_CLOCK_SELECT_LABEL_MISMATCH_RULE_ID,
        evidence={
            "reference": (source.reference,),
            "pin": (source.pin,),
            "pin_function": (source.pin_function,),
            "pin_role": (source.pin_role,),
            "pin_channel": (source.pin_channel,),
            "net": (source.net,),
            "net_role": (source.net_role,),
            "net_channel": (source.net_channel,),
        },
    )


@dataclass(frozen=True, slots=True)
class SpiClockSelectLabelMismatchCandidate(Candidate):
    """Candidate whose SPI role contradiction remains bound to its netlist."""

    source_evidence: SpiClockSelectLabelMismatchEvidence

    @classmethod
    def from_source_evidence(
        cls,
        source_evidence: SpiClockSelectLabelMismatchEvidence,
        *,
        subject: str,
        message: str,
    ) -> SpiClockSelectLabelMismatchCandidate:
        projection = project_spi_clock_select_label_mismatch_evidence(source_evidence)
        return cls(
            rule_id=projection.rule_id,
            subject=subject,
            message=message,
            evidence=projection.evidence,
            source_evidence=source_evidence,
        )

    def __post_init__(self) -> None:
        Candidate.__post_init__(self)
        projection = project_spi_clock_select_label_mismatch_evidence(self.source_evidence)
        if self.rule_id != projection.rule_id or self.evidence != projection.evidence:
            raise ValueError("SPI label candidate must match its typed source projection")
