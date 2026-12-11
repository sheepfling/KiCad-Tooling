"""Review fitted USB-C CC controller pins assigned directly to named rails."""

from __future__ import annotations

from .design_lint_rule_types import DesignLintRuleId
from .design_lint_types import Candidate
from .design_lint_usb_c_cc_named_rail_candidate_evidence import (
    USB_C_CC_NAMED_RAIL_RULE_ID,
    UsbCcNamedRailCandidate,
    build_usb_cc_named_rail_source_evidence,
)
from .named_rail_pin_evidence import assigned_named_rail_ic_pins
from .netlist_contract_models import NetlistContract

RULE_ID: DesignLintRuleId = USB_C_CC_NAMED_RAIL_RULE_ID


def usb_c_cc_signal_on_named_rail_candidates(
    observed: NetlistContract,
) -> tuple[Candidate, ...]:
    """Review unique fitted IC CC1/CC2 functions on supply/return-like labels.

    The exact CC role, fitted U/IC reference, complete pin inventory, and
    unambiguous direct rail assignment are review clues. A matching name does
    not establish the USB-C port role or the electrical requirement.
    """
    candidates: list[Candidate] = []
    for item in assigned_named_rail_ic_pins(observed):
        source_evidence = build_usb_cc_named_rail_source_evidence(observed, item)
        if source_evidence is None:
            continue
        role = source_evidence.role

        candidates.append(
            UsbCcNamedRailCandidate.from_source_evidence(
                source_evidence,
                subject=f"{item.pin}: {role} on {item.rail_role} net {item.net_name}",
                message=(
                    f"The fitted IC USB-C {role} function is assigned to a net whose label "
                    f"({item.net_name!r}) is recognized as {item.rail_role}. Review whether "
                    "this direct assignment is intentional. Function and label are review "
                    "clues, not proof of electrical potential, port role, Rp/Rd requirements, "
                    "or a defect; this check does not trace passive paths or assess PCB copper "
                    "or physical continuity."
                ),
            )
        )

    return tuple(sorted(candidates, key=lambda item: (item.subject.casefold(), item.subject)))
