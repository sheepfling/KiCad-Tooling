"""Typed source evidence and wire projection for USB SuperSpeed lane labels."""

from __future__ import annotations

import re
from dataclasses import dataclass
from typing import Literal, cast

from .bus_signal_pairs import (
    complementary_pin_function_key,
    usb_c_superspeed_lane_function_role,
    usb_ic_superspeed_lane_function_role,
)
from .component_references import is_integrated_circuit_reference
from .design_lint_rule_types import DesignLintRuleId
from .design_lint_types import Candidate, CandidateEvidenceProjection
from .netlist_contract_models import NetlistContract
from .netlist_pin_assignments import native_open_pins, netlist_pin_net_index

_RULE_ID: DesignLintRuleId = "bus.usb_c_superspeed_lane_label_mismatch"
_SUPER_SPEED_LABEL = re.compile(r"(?:usb(?:3)?(?:ss)?|ss|usbc[0-9]+)(tx|rx)([12])([pn+\-])")
LaneSide = Literal["positive", "negative"]
LaneRole = tuple[str, LaneSide]


def usb_superspeed_pin_function_role(
    reference: str,
    function: str,
) -> LaneRole | None:
    """Return a bounded connector or IC SuperSpeed lane role."""
    function_key = complementary_pin_function_key(function)
    if function_key.startswith(("stdass", "stdbss")):
        return cast(LaneRole | None, usb_c_superspeed_lane_function_role(function))
    if is_integrated_circuit_reference(reference):
        return cast(LaneRole | None, usb_ic_superspeed_lane_function_role(function))
    return None


def usb_superspeed_net_label_role(net: str) -> tuple[str, LaneSide] | None:
    """Return one unambiguous USB SuperSpeed lane role encoded in a net label."""
    observed_roles: set[tuple[str, LaneSide]] = set()
    for label_part in re.split(r"[/,]", net):
        match = _SUPER_SPEED_LABEL.fullmatch(complementary_pin_function_key(label_part.strip()))
        if match is None:
            continue
        direction, lane, polarity = match.groups()
        side: LaneSide = "positive" if polarity in {"p", "+"} else "negative"
        observed_roles.add((f"USB SuperSpeed {direction.upper()} lane {lane}", side))
    return next(iter(observed_roles)) if len(observed_roles) == 1 else None


@dataclass(frozen=True, slots=True)
class UsbCSuperspeedLaneMismatchEvidence:
    """One pin-function role that conflicts with its unique native net label."""

    observed: NetlistContract
    pin: str
    function: str
    pin_lane: str
    pin_side: LaneSide
    net: str
    net_lane: str
    net_side: LaneSide

    def __post_init__(self) -> None:
        functions = tuple(
            current_function
            for current_pin, current_function in self.observed.pin_functions.items()
            if current_pin == self.pin
        )
        reference, separator, _number = self.pin.rpartition(".")
        if not separator or len(functions) != 1 or functions[0] != self.function:
            raise ValueError("USB SuperSpeed pin function must match the retained netlist")
        if reference.casefold() in {item.casefold() for item in self.observed.dnp_components}:
            raise ValueError("USB SuperSpeed lane evidence requires a fitted endpoint")
        if self.pin.casefold() in native_open_pins(self.observed):
            raise ValueError("USB SuperSpeed lane endpoint cannot be explicitly unconnected")

        pin_role = usb_superspeed_pin_function_role(reference, self.function)
        if pin_role != (self.pin_lane, self.pin_side):
            raise ValueError("USB SuperSpeed pin role must match its native function")
        assignments = netlist_pin_net_index(self.observed).get(self.pin.casefold(), frozenset())
        if assignments != frozenset((self.net,)):
            raise ValueError("USB SuperSpeed lane evidence requires its unique native net")

        net_role = usb_superspeed_net_label_role(self.net)
        if net_role != (self.net_lane, self.net_side) or pin_role == net_role:
            raise ValueError("USB SuperSpeed net role must conflict with the native pin role")


def project_usb_c_superspeed_lane_evidence(
    source: UsbCSuperspeedLaneMismatchEvidence,
) -> CandidateEvidenceProjection:
    """Project the typed pin/net comparison into the established report fields."""
    return CandidateEvidenceProjection(
        rule_id=_RULE_ID,
        evidence={
            "pin": (source.pin,),
            "pin_function": (source.function,),
            "pin_lane": (source.pin_lane,),
            "pin_side": (source.pin_side,),
            "net": (source.net,),
            "net_lane": (source.net_lane,),
            "net_side": (source.net_side,),
        },
    )


@dataclass(frozen=True, slots=True)
class UsbCSuperspeedLaneMismatchCandidate(Candidate):
    """Candidate retaining the native lane and net-label comparison."""

    source_evidence: UsbCSuperspeedLaneMismatchEvidence

    @classmethod
    def from_source_evidence(
        cls,
        source_evidence: UsbCSuperspeedLaneMismatchEvidence,
        *,
        subject: str,
        message: str,
    ) -> UsbCSuperspeedLaneMismatchCandidate:
        projection = project_usb_c_superspeed_lane_evidence(source_evidence)
        return cls(
            rule_id=projection.rule_id,
            subject=subject,
            message=message,
            evidence=projection.evidence,
            source_evidence=source_evidence,
        )

    def __post_init__(self) -> None:
        Candidate.__post_init__(self)
        projection = project_usb_c_superspeed_lane_evidence(self.source_evidence)
        if self.rule_id != projection.rule_id or self.evidence != projection.evidence:
            raise ValueError("USB SuperSpeed lane fields must match their typed source projection")
