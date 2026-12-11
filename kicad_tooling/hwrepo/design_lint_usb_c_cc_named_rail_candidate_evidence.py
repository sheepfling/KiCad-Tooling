"""Source-bound evidence for USB-C CC pins assigned to named rails."""

from __future__ import annotations

from dataclasses import dataclass, field

from .bus_signal_roles import UsbCcRole, usb_c_cc_role
from .design_lint_rule_types import DesignLintRuleId
from .design_lint_types import Candidate, CandidateEvidenceProjection
from .named_rail_pin_evidence import (
    NamedRailPinEvidence,
    NamedRailPinSource,
    named_rail_pin_evidence_matches_source,
)
from .netlist_contract_models import NetlistContract

USB_C_CC_NAMED_RAIL_RULE_ID: DesignLintRuleId = "bus.usb_c_cc_signal_on_named_rail"


@dataclass(frozen=True, slots=True)
class UsbCcNamedRailSourceEvidence:
    """One named-rail CC pin and the unique CC1/CC2 pair in its source netlist."""

    pin_source: NamedRailPinSource
    role: UsbCcRole
    cc1_pin: str
    cc2_pin: str
    _source_netlist_json: str = field(init=False, repr=False, compare=False)

    def __post_init__(self) -> None:
        object.__setattr__(
            self,
            "_source_netlist_json",
            self.pin_source.observed.model_dump_json(),
        )
        self.validate_current_source()

    def validate_current_source(self) -> None:
        """Require the named-rail pin and complete CC pair to match current source."""
        observed = self.pin_source.observed
        evidence = self.pin_source.evidence
        if observed.model_dump_json() != self._source_netlist_json:
            raise ValueError("USB-C CC named-rail evidence is stale against its source netlist")
        if not named_rail_pin_evidence_matches_source(observed, evidence):
            raise ValueError("USB-C CC named-rail pin must match its current native source")
        if usb_c_cc_role(evidence.function) != self.role:
            raise ValueError("USB-C CC named-rail role must match its current native function")

        current_pair = _current_usb_cc_pair(observed, evidence.reference, evidence.inventory)
        if current_pair is None:
            raise ValueError("USB-C CC named-rail evidence requires one current CC1/CC2 pair")
        if current_pair != (self.cc1_pin, self.cc2_pin):
            raise ValueError("USB-C CC named-rail pair must match its current native functions")
        expected_pin = self.cc1_pin if self.role == "CC1" else self.cc2_pin
        if evidence.pin != expected_pin:
            raise ValueError("USB-C CC named-rail pin must be the selected CC role")


def _current_usb_cc_pair(
    observed: NetlistContract,
    reference: str,
    inventory: tuple[str, ...],
) -> tuple[str, str] | None:
    """Return one current CC1/CC2 pin pair if both belong to the full inventory."""
    pins_by_role: dict[UsbCcRole, list[str]] = {"CC1": [], "CC2": []}
    for pin, function in observed.pin_functions.items():
        pin_reference, separator, number = pin.rpartition(".")
        role = usb_c_cc_role(function)
        if (
            not separator
            or not number
            or pin_reference.casefold() != reference.casefold()
            or role is None
        ):
            continue
        pins_by_role[role].append(pin)

    if any(len(pins_by_role[role]) != 1 for role in ("CC1", "CC2")):
        return None
    cc1_pin, cc2_pin = pins_by_role["CC1"][0], pins_by_role["CC2"][0]
    inventory_numbers = {number.casefold() for number in inventory}
    if any(
        pin.rpartition(".")[2].casefold() not in inventory_numbers for pin in (cc1_pin, cc2_pin)
    ):
        return None
    return cc1_pin, cc2_pin


def build_usb_cc_named_rail_source_evidence(
    observed: NetlistContract,
    evidence: NamedRailPinEvidence,
) -> UsbCcNamedRailSourceEvidence | None:
    """Bind a named-rail pin when its current IC has one inventory-backed CC pair."""
    role = usb_c_cc_role(evidence.function)
    if role is None:
        return None
    pin_source = NamedRailPinSource(observed=observed, evidence=evidence)
    pair = _current_usb_cc_pair(observed, evidence.reference, evidence.inventory)
    if pair is None:
        return None
    selected_pin = pair[0] if role == "CC1" else pair[1]
    if evidence.pin != selected_pin:
        return None
    return UsbCcNamedRailSourceEvidence(
        pin_source=pin_source,
        role=role,
        cc1_pin=pair[0],
        cc2_pin=pair[1],
    )


def project_usb_cc_named_rail_evidence(
    source: UsbCcNamedRailSourceEvidence,
) -> CandidateEvidenceProjection:
    """Project source-validated CC and named-rail facts into the stable report fields."""
    source.validate_current_source()
    evidence = source.pin_source.evidence
    return CandidateEvidenceProjection(
        rule_id=USB_C_CC_NAMED_RAIL_RULE_ID,
        evidence={
            "pin": (evidence.pin,),
            "pin_function": (evidence.function,),
            "usb_c_cc_role": (source.role,),
            "assigned_net": (evidence.net_name,),
            "net_label_role_clue": (evidence.rail_role,),
            "component_pin_inventory": evidence.inventory,
        },
    )


@dataclass(frozen=True, slots=True)
class UsbCcNamedRailCandidate(Candidate):
    """USB-C CC review candidate retaining the exact typed source evidence."""

    source_evidence: UsbCcNamedRailSourceEvidence

    @classmethod
    def from_source_evidence(
        cls,
        source_evidence: UsbCcNamedRailSourceEvidence,
        *,
        subject: str,
        message: str,
    ) -> UsbCcNamedRailCandidate:
        projection = project_usb_cc_named_rail_evidence(source_evidence)
        return cls(
            rule_id=projection.rule_id,
            subject=subject,
            message=message,
            evidence=projection.evidence,
            source_evidence=source_evidence,
        )

    def __post_init__(self) -> None:
        Candidate.__post_init__(self)
        projection = project_usb_cc_named_rail_evidence(self.source_evidence)
        if self.rule_id != projection.rule_id or self.evidence != projection.evidence:
            raise ValueError("USB-C CC named-rail fields must match their source projection")
