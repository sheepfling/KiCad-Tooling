"""Bind one-sided-open USB-C SBU findings to their native role pair."""

from __future__ import annotations

from dataclasses import dataclass

from .design_lint_rule_types import DesignLintRuleId
from .design_lint_types import Candidate, CandidateEvidenceProjection
from .usb_c_sbu_pair_analysis import UsbCSbuRolePair, usb_c_sbu_role_pairs

USB_C_SBU_UNCONNECTED_PIN_RULE_ID: DesignLintRuleId = "bus.usb_c_sbu_unconnected_pin"


@dataclass(frozen=True, slots=True)
class UsbCSbuUnconnectedPinFindingEvidence:
    """Keep the open SBU pin and assigned peer bound to one current pair."""

    pair: UsbCSbuRolePair
    pin: str
    function: str
    paired_pin: str
    paired_function: str
    paired_net: str

    def __post_init__(self) -> None:
        if self.pair not in usb_c_sbu_role_pairs(
            self.pair.observed,
            netlist_sha256=self.pair.netlist_sha256,
        ):
            raise ValueError("USB-C SBU evidence must retain a current unique role pair")
        sbu1, sbu2 = self.pair.sbu1, self.pair.sbu2
        valid_sbu1_open = (
            self.pin == sbu1.pin
            and self.function == sbu1.function
            and self.paired_pin == sbu2.pin
            and self.paired_function == sbu2.function
            and not sbu1.nets
            and sbu2.nets == frozenset({self.paired_net})
        )
        valid_sbu2_open = (
            self.pin == sbu2.pin
            and self.function == sbu2.function
            and self.paired_pin == sbu1.pin
            and self.paired_function == sbu1.function
            and not sbu2.nets
            and sbu1.nets == frozenset({self.paired_net})
        )
        if not valid_sbu1_open and not valid_sbu2_open:
            raise ValueError("USB-C SBU evidence must retain one open pin and its unique peer net")

    @property
    def subject(self) -> str:
        return f"{self.pin}: {self.function}"

    @property
    def message(self) -> str:
        return (
            f"This fitted IC {self.function} pin is unassigned while its paired "
            f"{self.paired_function} pin {self.paired_pin} is assigned to "
            f"{self.paired_net}. Review whether this partial SBU path is intentional "
            "or a connection is missing. Function names do not establish controller "
            "identity, alternate-mode use, or PCB routing."
        )


def project_usb_c_sbu_unconnected_pin_evidence(
    source: UsbCSbuUnconnectedPinFindingEvidence,
) -> CandidateEvidenceProjection:
    """Project source-bound SBU evidence into the established finding fields."""
    return CandidateEvidenceProjection(
        rule_id=USB_C_SBU_UNCONNECTED_PIN_RULE_ID,
        evidence={
            source.pin: (),
            "function": (source.function,),
            "usb_c_sbu_role": (source.function,),
            "paired_pin": (source.paired_pin,),
            "paired_function": (source.paired_function,),
            "paired_net": (source.paired_net,),
        },
    )


@dataclass(frozen=True, slots=True)
class UsbCSbuUnconnectedPinCandidate(Candidate):
    """Candidate whose fields stay matched to its typed SBU pair evidence."""

    source_evidence: UsbCSbuUnconnectedPinFindingEvidence

    @classmethod
    def from_source_evidence(
        cls,
        source_evidence: UsbCSbuUnconnectedPinFindingEvidence,
    ) -> UsbCSbuUnconnectedPinCandidate:
        projection = project_usb_c_sbu_unconnected_pin_evidence(source_evidence)
        return cls(
            rule_id=projection.rule_id,
            subject=source_evidence.subject,
            message=source_evidence.message,
            evidence=projection.evidence,
            source_evidence=source_evidence,
        )

    def __post_init__(self) -> None:
        Candidate.__post_init__(self)
        projection = project_usb_c_sbu_unconnected_pin_evidence(self.source_evidence)
        if (
            self.rule_id != projection.rule_id
            or self.subject != self.source_evidence.subject
            or self.message != self.source_evidence.message
            or self.evidence != projection.evidence
        ):
            raise ValueError("USB-C SBU fields must match their typed source projection")
