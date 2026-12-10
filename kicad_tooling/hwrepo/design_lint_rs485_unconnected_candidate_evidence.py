"""Typed source records and report projections for one-sided-open RS-485 pairs."""

from __future__ import annotations

from dataclasses import dataclass
from typing import Literal, Self

from .design_lint_rule_types import DesignLintRuleId
from .design_lint_types import Candidate, CandidateEvidenceProjection
from .rs485_data_functions import rs485_data_report_role
from .rs485_line_functions import rs485_bus_line_role
from .rs485_unconnected_pin_inventory import Rs485OneSidedOpenPinPair

RS485_UNCONNECTED_DATA_RULE_ID: DesignLintRuleId = "bus.rs485_unconnected_data_pin"
RS485_UNCONNECTED_LINE_RULE_ID: DesignLintRuleId = "bus.rs485_unconnected_line_pin"

Rs485DataReportRole = Literal["driver-input", "receiver-output"]
Rs485LineReportRole = Literal["a", "b"]


@dataclass(frozen=True, slots=True)
class Rs485UnconnectedDataPinEvidence:
    """Validate and project one open D/DI or R/RO source pair."""

    pair: Rs485OneSidedOpenPinPair
    open_role: Rs485DataReportRole
    paired_role: Rs485DataReportRole

    def __post_init__(self) -> None:
        if (
            rs485_data_report_role(self.pair.open_pin.function) != self.open_role
            or rs485_data_report_role(self.pair.paired_pin.function) != self.paired_role
            or self.open_role == self.paired_role
        ):
            raise ValueError("RS-485 data evidence roles must match the current native pair")

    @classmethod
    def from_pair(cls, pair: Rs485OneSidedOpenPinPair) -> Self:
        """Bind the two data roles to the source-validated partial pair."""
        open_role = rs485_data_report_role(pair.open_pin.function)
        paired_role = rs485_data_report_role(pair.paired_pin.function)
        if open_role is None or paired_role is None:
            raise ValueError("RS-485 data evidence requires recognized D/R pin functions")
        return cls(pair=pair, open_role=open_role, paired_role=paired_role)

    def projection(self) -> CandidateEvidenceProjection:
        """Preserve the established report fields for the open data pin."""
        return project_rs485_unconnected_data_pin_evidence(self)


def project_rs485_unconnected_data_pin_evidence(
    source: Rs485UnconnectedDataPinEvidence,
) -> CandidateEvidenceProjection:
    """Project one source-validated open D/DI or R/RO pair to report fields."""
    pair = source.pair
    return CandidateEvidenceProjection(
        rule_id=RS485_UNCONNECTED_DATA_RULE_ID,
        evidence={
            pair.open_pin.pin: (),
            "function": (pair.open_pin.function,),
            "rs485_data_role": (source.open_role,),
            "paired_pin": (pair.paired_pin.pin,),
            "paired_function": (pair.paired_pin.function,),
            "paired_role": (source.paired_role,),
            "paired_net": (pair.paired_net,),
            "identity_basis": (pair.inventory.identity_basis,),
        },
    )


@dataclass(frozen=True, slots=True)
class Rs485UnconnectedLinePinEvidence:
    """Validate and project one open A/B bus-line source pair."""

    pair: Rs485OneSidedOpenPinPair
    open_role: Rs485LineReportRole
    paired_role: Rs485LineReportRole

    def __post_init__(self) -> None:
        if (
            rs485_bus_line_role(self.pair.open_pin.function) != self.open_role
            or rs485_bus_line_role(self.pair.paired_pin.function) != self.paired_role
            or self.open_role == self.paired_role
        ):
            raise ValueError("RS-485 line evidence roles must match the current native pair")

    @classmethod
    def from_pair(cls, pair: Rs485OneSidedOpenPinPair) -> Self:
        """Bind the two A/B roles to the source-validated partial pair."""
        open_role = rs485_bus_line_role(pair.open_pin.function)
        paired_role = rs485_bus_line_role(pair.paired_pin.function)
        if open_role is None or paired_role is None:
            raise ValueError("RS-485 line evidence requires exact A/B pin functions")
        return cls(pair=pair, open_role=open_role, paired_role=paired_role)

    def projection(self) -> CandidateEvidenceProjection:
        """Preserve the established report fields for the open bus-line pin."""
        return project_rs485_unconnected_line_pin_evidence(self)


def project_rs485_unconnected_line_pin_evidence(
    source: Rs485UnconnectedLinePinEvidence,
) -> CandidateEvidenceProjection:
    """Project one source-validated open A/B pair to report fields."""
    pair = source.pair
    return CandidateEvidenceProjection(
        rule_id=RS485_UNCONNECTED_LINE_RULE_ID,
        evidence={
            "component": (pair.inventory.reference,),
            "open_pin": (pair.open_pin.pin,),
            "open_function": (pair.open_pin.function,),
            "open_role": (source.open_role,),
            "paired_pin": (pair.paired_pin.pin,),
            "paired_function": (pair.paired_pin.function,),
            "paired_net": (pair.paired_net,),
            "identity_basis": (pair.inventory.identity_basis,),
            "component_pin_inventory": pair.inventory.pin_numbers,
        },
    )


@dataclass(frozen=True, slots=True)
class Rs485UnconnectedDataPinCandidate(Candidate):
    """Retain the exact native D/R pair behind its stable report fields."""

    source_evidence: Rs485UnconnectedDataPinEvidence

    @classmethod
    def from_source_evidence(
        cls,
        source_evidence: Rs485UnconnectedDataPinEvidence,
        *,
        subject: str,
        message: str,
    ) -> Self:
        projection = project_rs485_unconnected_data_pin_evidence(source_evidence)
        return cls(
            rule_id=projection.rule_id,
            subject=subject,
            message=message,
            evidence=projection.evidence,
            source_evidence=source_evidence,
        )

    def __post_init__(self) -> None:
        Candidate.__post_init__(self)
        projection = project_rs485_unconnected_data_pin_evidence(self.source_evidence)
        if self.rule_id != projection.rule_id:
            raise ValueError("RS-485 data rule must match its source evidence")
        if self.evidence != projection.evidence:
            raise ValueError("RS-485 data evidence must match its typed projection")


@dataclass(frozen=True, slots=True)
class Rs485UnconnectedLinePinCandidate(Candidate):
    """Retain the exact native A/B pair behind its stable report fields."""

    source_evidence: Rs485UnconnectedLinePinEvidence

    @classmethod
    def from_source_evidence(
        cls,
        source_evidence: Rs485UnconnectedLinePinEvidence,
        *,
        subject: str,
        message: str,
    ) -> Self:
        projection = project_rs485_unconnected_line_pin_evidence(source_evidence)
        return cls(
            rule_id=projection.rule_id,
            subject=subject,
            message=message,
            evidence=projection.evidence,
            source_evidence=source_evidence,
        )

    def __post_init__(self) -> None:
        Candidate.__post_init__(self)
        projection = project_rs485_unconnected_line_pin_evidence(self.source_evidence)
        if self.rule_id != projection.rule_id:
            raise ValueError("RS-485 line rule must match its source evidence")
        if self.evidence != projection.evidence:
            raise ValueError("RS-485 line evidence must match its typed projection")
