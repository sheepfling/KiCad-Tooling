"""Review USB-C SBU controller pins assigned to one schematic net."""

from __future__ import annotations

from .design_lint_types import Candidate
from .design_lint_usb_c_sbu_same_net_candidate_evidence import (
    USB_C_SBU_SAME_NET_RULE_ID,
    UsbCSbuSameNetCandidate,
    UsbCSbuSameNetFindingEvidence,
)
from .model_primitives import Digest
from .netlist_contract_models import NetlistContract
from .usb_c_sbu_pair_analysis import usb_c_sbu_role_pairs

RULE_ID = USB_C_SBU_SAME_NET_RULE_ID


def usb_c_sbu_same_net_candidates(
    observed: NetlistContract,
    *,
    netlist_sha256: Digest | None = None,
) -> tuple[Candidate, ...]:
    """Review one fitted controller with unique, assigned SBU1/SBU2 pins on one net.

    Function names and net assignments identify candidates only. The check
    excludes incomplete or ambiguous evidence and does not assert that the
    SBU lines must remain separate for a particular design.
    """
    findings: list[Candidate] = []
    for pair in usb_c_sbu_role_pairs(observed, netlist_sha256=netlist_sha256):
        if pair.has_out_of_inventory_role:
            continue
        if len(pair.sbu1.nets) != 1 or pair.sbu1.nets != pair.sbu2.nets:
            continue
        if pair.sbu1.electrical_type == pair.sbu2.electrical_type == "output":
            continue
        net = next(iter(pair.sbu1.nets))
        source_evidence = UsbCSbuSameNetFindingEvidence(pair=pair, net=net)
        findings.append(UsbCSbuSameNetCandidate.from_source_evidence(source_evidence))
    return tuple(sorted(findings, key=lambda item: (item.subject.casefold(), item.subject)))
