"""Typed source evidence for USB-C SBU1/SBU2 same-net review candidates."""

from __future__ import annotations

from dataclasses import dataclass

from .design_lint_rule_types import DesignLintRuleId
from .design_lint_types import Candidate, CandidateEvidenceProjection
from .model_primitives import Digest
from .netlist_contract_models import NetlistContract
from .usb_c_sbu_pair_analysis import UsbCSbuRolePair, usb_c_sbu_role_pairs

USB_C_SBU_SAME_NET_RULE_ID: DesignLintRuleId = "bus.usb_c_sbu_same_net"


@dataclass(frozen=True, slots=True)
class UsbCSbuSameNetFindingEvidence:
    """Keep one controller's SBU pair bound to its observed native source."""

    pair: UsbCSbuRolePair
    net: str

    def __post_init__(self) -> None:
        current_pairs = usb_c_sbu_role_pairs(
            self.pair.observed,
            netlist_sha256=self.pair.netlist_sha256,
        )
        if self.pair not in current_pairs or self.pair.has_out_of_inventory_role:
            raise ValueError("USB-C SBU evidence must retain a current complete role pair")
        expected_nets = frozenset({self.net})
        if self.pair.sbu1.nets != expected_nets or self.pair.sbu2.nets != expected_nets:
            raise ValueError("USB-C SBU pins must retain their unique exact net assignment")
        if self.pair.sbu1.electrical_type == self.pair.sbu2.electrical_type == "output":
            raise ValueError("Two native USB-C SBU outputs are left to ERC")

    @property
    def observed(self) -> NetlistContract:
        return self.pair.observed

    @property
    def netlist_sha256(self) -> Digest | None:
        return self.pair.netlist_sha256

    @property
    def component(self) -> str:
        return self.pair.component

    @property
    def sbu1_pin(self) -> str:
        return self.pair.sbu1.pin

    @property
    def sbu1_function(self) -> str:
        return self.pair.sbu1.function

    @property
    def sbu1_electrical_type(self) -> str:
        return self.pair.sbu1.electrical_type

    @property
    def sbu2_pin(self) -> str:
        return self.pair.sbu2.pin

    @property
    def sbu2_function(self) -> str:
        return self.pair.sbu2.function

    @property
    def sbu2_electrical_type(self) -> str:
        return self.pair.sbu2.electrical_type

    @property
    def subject(self) -> str:
        return f"{self.component}: USB-C SBU1/SBU2 pins share {self.net}"

    @property
    def message(self) -> str:
        return (
            f"The fitted USB-C controller {self.component} has SBU1 pin {self.sbu1_pin} "
            f"({self.sbu1_function}) and SBU2 pin {self.sbu2_pin} ({self.sbu2_function}) "
            f"assigned to one schematic net ({self.net}). Review the exact controller "
            "pinout and intended port map. This does not establish that the lines must be "
            "separate, prove USB-C behavior, or assess PCB copper or physical continuity."
        )


def project_usb_c_sbu_same_net_evidence(
    source: UsbCSbuSameNetFindingEvidence,
) -> CandidateEvidenceProjection:
    """Project typed source evidence into the established finding fields."""
    return CandidateEvidenceProjection(
        rule_id=USB_C_SBU_SAME_NET_RULE_ID,
        evidence={
            "component": (source.component,),
            "SBU1_pin": (source.sbu1_pin,),
            "SBU1_function": (source.sbu1_function,),
            "SBU2_pin": (source.sbu2_pin,),
            "SBU2_function": (source.sbu2_function,),
            "net": (source.net,),
        },
    )


@dataclass(frozen=True, slots=True)
class UsbCSbuSameNetCandidate(Candidate):
    """Candidate whose report projection remains bound to the SBU source."""

    source_evidence: UsbCSbuSameNetFindingEvidence

    @classmethod
    def from_source_evidence(
        cls,
        source_evidence: UsbCSbuSameNetFindingEvidence,
    ) -> UsbCSbuSameNetCandidate:
        projection = project_usb_c_sbu_same_net_evidence(source_evidence)
        return cls(
            rule_id=projection.rule_id,
            subject=source_evidence.subject,
            message=source_evidence.message,
            evidence=projection.evidence,
            source_evidence=source_evidence,
        )

    def __post_init__(self) -> None:
        Candidate.__post_init__(self)
        projection = project_usb_c_sbu_same_net_evidence(self.source_evidence)
        if (
            self.rule_id != projection.rule_id
            or self.subject != self.source_evidence.subject
            or self.message != self.source_evidence.message
            or self.evidence != projection.evidence
        ):
            raise ValueError("USB-C SBU fields must match their typed source projection")
