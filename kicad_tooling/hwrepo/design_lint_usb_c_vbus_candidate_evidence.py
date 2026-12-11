"""Typed report projection for USB-C VBUS capacitance review candidates."""

from __future__ import annotations

import json
from dataclasses import dataclass, field

from .design_lint_rule_types import DesignLintRuleId
from .design_lint_types import Candidate, CandidateEvidenceProjection
from .netlist_contract_models import NetlistContract
from .usb_c_ports import UsbCPortRosterContext
from .usb_c_vbus_review import UsbCVbusCapacitanceGap

_USB_C_VBUS_CAPACITANCE_REVIEW: DesignLintRuleId = "bus.usb_c_vbus_capacitance_review"


@dataclass(frozen=True, slots=True)
class UsbCVbusCapacitanceReviewEvidence:
    """Port observations bound to the native netlist and authored scope."""

    gap: UsbCVbusCapacitanceGap
    observed: NetlistContract
    roster: UsbCPortRosterContext
    declared_connector_references: tuple[str, ...]
    _source_netlist_json: str = field(init=False, repr=False, compare=False)
    _roster_signature: str = field(init=False, repr=False, compare=False)
    _declared_references: tuple[str, ...] = field(init=False, repr=False, compare=False)

    def __post_init__(self) -> None:
        declared = tuple(self.declared_connector_references)
        object.__setattr__(self, "declared_connector_references", declared)
        object.__setattr__(self, "_source_netlist_json", self.observed.model_dump_json())
        object.__setattr__(self, "_roster_signature", _roster_signature(self.roster))
        object.__setattr__(self, "_declared_references", declared)
        self.validate_current_source()

    def validate_current_source(self) -> None:
        """Reject projection after the native netlist or authored scope changes."""
        if self.observed.model_dump_json() != self._source_netlist_json:
            raise ValueError("USB-C VBUS evidence is stale against its source netlist")
        if _roster_signature(self.roster) != self._roster_signature:
            raise ValueError("USB-C VBUS evidence is stale against its source port map")
        if self.declared_connector_references != self._declared_references:
            raise ValueError("USB-C VBUS evidence is stale against its connector scope")


def _roster_signature(roster: UsbCPortRosterContext) -> str:
    analysis = roster.analysis.model_dump_json() if roster.analysis is not None else None
    return json.dumps(
        {
            "state": roster.state,
            "analysis": analysis,
            "source_path": roster.source_path,
            "source_sha256": roster.source_sha256,
        },
        sort_keys=True,
        separators=(",", ":"),
    )


def project_usb_c_vbus_capacitance_evidence(
    source: UsbCVbusCapacitanceReviewEvidence,
) -> CandidateEvidenceProjection:
    source.validate_current_source()
    gap = source.gap
    evidence: dict[str, tuple[str, ...]] = {
        "connector": (gap.connector,),
        "CC1_pins": gap.cc1_pins,
        "CC2_pins": gap.cc2_pins,
        "VBUS_pin_assignments": tuple(f"{pin}={net}" for pin, net in gap.vbus_pin_assignments),
        "return_pin_assignments": tuple(f"{pin}={net}" for pin, net in gap.return_pin_assignments),
        "VBUS_net": (gap.vbus_net,),
        "return_net": (gap.return_net,),
        "capacitor_touchpoints": gap.capacitor_touchpoints or ("none",),
        "VBUS_capacitance_scope": (gap.review_scope,),
    }
    if gap.electrical_contract_path is not None:
        evidence["electrical_contract_path"] = (gap.electrical_contract_path,)
    if gap.electrical_contract_sha256 is not None:
        evidence["electrical_contract_sha256"] = (gap.electrical_contract_sha256,)
    return CandidateEvidenceProjection(rule_id=_USB_C_VBUS_CAPACITANCE_REVIEW, evidence=evidence)


@dataclass(frozen=True, slots=True)
class UsbCVbusCapacitanceReviewCandidate(Candidate):
    """Review prompt retaining its native port/capacitor evidence."""

    source_evidence: UsbCVbusCapacitanceReviewEvidence

    @classmethod
    def from_source_evidence(
        cls,
        source_evidence: UsbCVbusCapacitanceReviewEvidence,
        *,
        subject: str,
        message: str,
    ) -> UsbCVbusCapacitanceReviewCandidate:
        projection = project_usb_c_vbus_capacitance_evidence(source_evidence)
        return cls(
            rule_id=projection.rule_id,
            subject=subject,
            message=message,
            evidence=projection.evidence,
            source_evidence=source_evidence,
        )

    def __post_init__(self) -> None:
        Candidate.__post_init__(self)
        projection = project_usb_c_vbus_capacitance_evidence(self.source_evidence)
        if self.rule_id != projection.rule_id or self.evidence != projection.evidence:
            raise ValueError("USB-C VBUS fields must match their typed source projection")
