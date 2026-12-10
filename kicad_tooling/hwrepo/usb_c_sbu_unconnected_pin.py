"""Review asymmetric direct assignments on fitted USB-C SBU function pairs."""

from __future__ import annotations

from dataclasses import dataclass

from .design_lint_types import Candidate
from .design_lint_usb_c_sbu_unconnected_pin_candidate_evidence import (
    USB_C_SBU_UNCONNECTED_PIN_RULE_ID,
    UsbCSbuUnconnectedPinCandidate,
    UsbCSbuUnconnectedPinFindingEvidence,
)
from .model_primitives import Digest
from .netlist_contract_models import NetlistContract
from .usb_c_sbu_pair_analysis import UsbCSbuRolePair, usb_c_sbu_role_pairs

RULE_ID = USB_C_SBU_UNCONNECTED_PIN_RULE_ID


@dataclass(frozen=True, slots=True)
class UnconnectedUsbCSbuPin:
    """One unassigned SBU role beside its uniquely assigned native peer."""

    pair: UsbCSbuRolePair
    pin: str
    function: str
    paired_pin: str
    paired_function: str
    paired_net: str


def unconnected_usb_c_sbu_pins(
    observed: NetlistContract,
    *,
    netlist_sha256: Digest | None = None,
) -> tuple[UnconnectedUsbCSbuPin, ...]:
    """Find one open SBU pin beside its uniquely assigned SBU peer on a fitted IC.

    Native pin functions are only a review clue. A fully open pair, duplicate
    roles, incomplete inventory, DNP part, or ambiguous net assignment is
    omitted because those cases do not establish an active partial path.
    """
    found: list[UnconnectedUsbCSbuPin] = []
    for pair in usb_c_sbu_role_pairs(observed, netlist_sha256=netlist_sha256):
        if not pair.sbu1.nets and len(pair.sbu2.nets) == 1:
            found.append(
                UnconnectedUsbCSbuPin(
                    pair=pair,
                    pin=pair.sbu1.pin,
                    function=pair.sbu1.function,
                    paired_pin=pair.sbu2.pin,
                    paired_function=pair.sbu2.function,
                    paired_net=next(iter(pair.sbu2.nets)),
                )
            )
        elif not pair.sbu2.nets and len(pair.sbu1.nets) == 1:
            found.append(
                UnconnectedUsbCSbuPin(
                    pair=pair,
                    pin=pair.sbu2.pin,
                    function=pair.sbu2.function,
                    paired_pin=pair.sbu1.pin,
                    paired_function=pair.sbu1.function,
                    paired_net=next(iter(pair.sbu1.nets)),
                )
            )
    return tuple(sorted(found, key=lambda item: (item.pin.casefold(), item.function.casefold())))


def usb_c_sbu_unconnected_pin_candidates(
    observed: NetlistContract,
    *,
    netlist_sha256: Digest | None = None,
) -> tuple[Candidate, ...]:
    """Build localized, source-bound review prompts for asymmetric SBU pins."""
    findings = (
        UsbCSbuUnconnectedPinCandidate.from_source_evidence(
            UsbCSbuUnconnectedPinFindingEvidence(
                pair=item.pair,
                pin=item.pin,
                function=item.function,
                paired_pin=item.paired_pin,
                paired_function=item.paired_function,
                paired_net=item.paired_net,
            )
        )
        for item in unconnected_usb_c_sbu_pins(observed, netlist_sha256=netlist_sha256)
    )
    return tuple(findings)
