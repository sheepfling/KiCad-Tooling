"""Typed source evidence for USB SuperSpeed lane-label mismatches."""

from __future__ import annotations

import re
from dataclasses import dataclass
from typing import Literal

from .bus_signal_pairs import (
    complementary_pin_function_key,
    usb_c_superspeed_lane_function_role,
    usb_ic_superspeed_lane_function_role,
)
from .component_references import is_integrated_circuit_reference
from .design_lint_rule_types import DesignLintRuleId
from .design_lint_types import Candidate, CandidateEvidenceProjection
from .model_primitives import Digest
from .netlist_contract_models import NetlistContract
from .netlist_pin_assignments import NetlistExactPinNetIndex, netlist_exact_pin_net_index

USB_SUPERSPEED_LANE_LABEL_MISMATCH_RULE_ID: DesignLintRuleId = (
    "bus.usb_c_superspeed_lane_label_mismatch"
)
UsbSuperSpeedDirection = Literal["TX", "RX"]
UsbSuperSpeedLane = Literal["1", "2"]
UsbSuperSpeedSide = Literal["positive", "negative"]
_SUPER_SPEED_LABEL = re.compile(r"(?:usb(?:3)?(?:ss)?|ss|usbc[0-9]+)(tx|rx)([12])([pn+\-])")


@dataclass(frozen=True, slots=True)
class UsbSuperSpeedLaneRole:
    """One supported direction, lane, and polarity identity."""

    direction: UsbSuperSpeedDirection
    lane: UsbSuperSpeedLane
    side: UsbSuperSpeedSide

    @property
    def lane_name(self) -> str:
        return f"USB SuperSpeed {self.direction} lane {self.lane}"


def _typed_role(role: tuple[str, str] | None) -> UsbSuperSpeedLaneRole | None:
    if role is None:
        return None
    family, side = role
    match = re.fullmatch(r"USB SuperSpeed (TX|RX) lane ([12])", family)
    if match is None or side not in {"positive", "negative"}:
        return None
    direction, lane = match.groups()
    return UsbSuperSpeedLaneRole(
        direction=direction,  # type: ignore[arg-type] -- narrowed by the exact regex above
        lane=lane,  # type: ignore[arg-type] -- narrowed by the exact regex above
        side=side,  # type: ignore[arg-type] -- narrowed by the exact set above
    )


def usb_superspeed_pin_role(reference: str, function: str) -> UsbSuperSpeedLaneRole | None:
    """Classify the rule's existing connector and integrated-circuit pin forms."""
    function_key = complementary_pin_function_key(function)
    role = (
        usb_c_superspeed_lane_function_role(function)
        if function_key.startswith(("stdass", "stdbss"))
        else None
    )
    if role is None and is_integrated_circuit_reference(reference):
        role = usb_ic_superspeed_lane_function_role(function)
    return _typed_role(role)


def usb_superspeed_net_label_role(net: str) -> UsbSuperSpeedLaneRole | None:
    """Return a role only when label segments agree on one explicit identity."""
    observed_roles: set[UsbSuperSpeedLaneRole] = set()
    for label_part in re.split(r"[/,]", net):
        match = _SUPER_SPEED_LABEL.fullmatch(complementary_pin_function_key(label_part.strip()))
        if match is None:
            continue
        direction, lane, polarity = match.groups()
        observed_roles.add(
            UsbSuperSpeedLaneRole(
                direction=direction.upper(),  # type: ignore[arg-type] -- regex bounds values
                lane=lane,  # type: ignore[arg-type] -- regex bounds values
                side="positive" if polarity in {"p", "+"} else "negative",
            )
        )
    return next(iter(observed_roles)) if len(observed_roles) == 1 else None


@dataclass(frozen=True, slots=True)
class UsbSuperSpeedLaneLabelEvidence:
    """One pin/net identity conflict retained against its observed netlist."""

    observed: NetlistContract
    netlist_sha256: Digest | None
    pin: str
    function: str
    pin_role: UsbSuperSpeedLaneRole
    net: str
    net_role: UsbSuperSpeedLaneRole

    def __post_init__(self) -> None:
        if self.observed.pin_functions.get(self.pin) != self.function:
            raise ValueError("USB SuperSpeed pin function must match its source netlist")
        reference, separator, _number = self.pin.rpartition(".")
        if not separator or reference.casefold() in {
            item.casefold() for item in self.observed.dnp_components
        }:
            raise ValueError("USB SuperSpeed evidence requires a fitted pin reference")
        if usb_superspeed_pin_role(reference, self.function) != self.pin_role:
            raise ValueError("USB SuperSpeed pin role must match its source function")

        pin_nets: NetlistExactPinNetIndex = netlist_exact_pin_net_index(self.observed)
        assigned_nets = pin_nets.get(self.pin, frozenset())
        if assigned_nets != {self.net}:
            raise ValueError("USB SuperSpeed net must be the pin's unique source assignment")
        if usb_superspeed_net_label_role(self.net) != self.net_role:
            raise ValueError("USB SuperSpeed net role must match its explicit source label")
        if self.pin_role == self.net_role:
            raise ValueError("USB SuperSpeed evidence requires conflicting lane identities")

    @property
    def subject(self) -> str:
        return f"{self.pin}: {self.function} on {self.net}"

    @property
    def message(self) -> str:
        return (
            f"Pin function identifies {self.pin_role.lane_name.removeprefix('USB SuperSpeed ')} "
            f"{self.pin_role.side}, but net label {self.net!r} identifies "
            f"{self.net_role.lane_name} {self.net_role.side}. Review the endpoint mapping and "
            "labels; neither name establishes the intended lane assignment or routed connection."
        )


def project_usb_superspeed_lane_label_evidence(
    source: UsbSuperSpeedLaneLabelEvidence,
) -> CandidateEvidenceProjection:
    """Project typed pin and label identities into the established report fields."""
    return CandidateEvidenceProjection(
        rule_id=USB_SUPERSPEED_LANE_LABEL_MISMATCH_RULE_ID,
        evidence={
            "pin": (source.pin,),
            "pin_function": (source.function,),
            "pin_lane": (source.pin_role.lane_name,),
            "pin_side": (source.pin_role.side,),
            "net": (source.net,),
            "net_lane": (source.net_role.lane_name,),
            "net_side": (source.net_role.side,),
        },
    )


@dataclass(frozen=True, slots=True)
class UsbSuperSpeedLaneLabelCandidate(Candidate):
    """USB SuperSpeed candidate retaining its typed source and stable projection."""

    source_evidence: UsbSuperSpeedLaneLabelEvidence

    @classmethod
    def from_source_evidence(
        cls,
        source_evidence: UsbSuperSpeedLaneLabelEvidence,
    ) -> UsbSuperSpeedLaneLabelCandidate:
        projection = project_usb_superspeed_lane_label_evidence(source_evidence)
        return cls(
            rule_id=projection.rule_id,
            subject=source_evidence.subject,
            message=source_evidence.message,
            evidence=projection.evidence,
            source_evidence=source_evidence,
        )

    def __post_init__(self) -> None:
        Candidate.__post_init__(self)
        projection = project_usb_superspeed_lane_label_evidence(self.source_evidence)
        if (
            self.rule_id != projection.rule_id
            or self.subject != self.source_evidence.subject
            or self.message != self.source_evidence.message
            or self.evidence != projection.evidence
        ):
            raise ValueError("USB SuperSpeed fields must match their typed source projection")
