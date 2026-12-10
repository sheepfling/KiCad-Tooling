"""Review explicit USB SuperSpeed endpoint functions against net labels."""

from __future__ import annotations

from .design_lint_types import Candidate
from .design_lint_usb_superspeed_lane_label_candidate_evidence import (
    UsbSuperSpeedLaneLabelCandidate,
    UsbSuperSpeedLaneLabelEvidence,
    usb_superspeed_net_label_role,
    usb_superspeed_pin_role,
)
from .model_primitives import Digest
from .netlist_contract_models import NetlistContract
from .netlist_pin_assignments import NetlistExactPinNetIndex, netlist_exact_pin_net_index


def usb_c_superspeed_lane_label_mismatch_candidates(
    observed: NetlistContract,
    *,
    netlist_sha256: Digest | None = None,
) -> tuple[Candidate, ...]:
    """Review explicit lane, direction, or polarity conflicts at USB SuperSpeed endpoints."""
    nets_by_pin: NetlistExactPinNetIndex = netlist_exact_pin_net_index(observed)

    dnp_references = {reference.casefold() for reference in observed.dnp_components}
    findings: list[Candidate] = []
    for pin, function in sorted(observed.pin_functions.items()):
        reference, separator, _number = pin.rpartition(".")
        if not separator or reference.casefold() in dnp_references:
            continue
        pin_role = usb_superspeed_pin_role(reference, function)
        assigned_nets = nets_by_pin.get(pin, frozenset())
        if pin_role is None or len(assigned_nets) != 1:
            continue
        net = next(iter(assigned_nets))
        net_role = usb_superspeed_net_label_role(net)
        if net_role is None or net_role == pin_role:
            continue

        source_evidence = UsbSuperSpeedLaneLabelEvidence(
            observed=observed,
            netlist_sha256=netlist_sha256,
            pin=pin,
            function=function,
            pin_role=pin_role,
            net=net,
            net_role=net_role,
        )
        findings.append(UsbSuperSpeedLaneLabelCandidate.from_source_evidence(source_evidence))
    return tuple(findings)
