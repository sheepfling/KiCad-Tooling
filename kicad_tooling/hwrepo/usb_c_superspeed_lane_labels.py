"""Review explicit USB SuperSpeed endpoint functions against net labels."""

from __future__ import annotations

from .design_lint_types import Candidate
from .design_lint_usb_c_superspeed_lane_candidate_evidence import (
    UsbCSuperspeedLaneMismatchCandidate,
    UsbCSuperspeedLaneMismatchEvidence,
    usb_superspeed_net_label_role,
    usb_superspeed_pin_function_role,
)
from .netlist_contract_models import NetlistContract
from .netlist_pin_assignments import native_open_pins, netlist_pin_net_index


def usb_c_superspeed_lane_label_mismatch_candidates(
    observed: NetlistContract,
) -> tuple[Candidate, ...]:
    """Review explicit lane, direction, or polarity conflicts at USB SuperSpeed endpoints."""
    nets_by_pin = netlist_pin_net_index(observed)

    dnp_references = {reference.casefold() for reference in observed.dnp_components}
    open_pins = native_open_pins(observed)
    findings: list[Candidate] = []
    for pin, function in sorted(observed.pin_functions.items()):
        reference, separator, _number = pin.rpartition(".")
        if not separator or reference.casefold() in dnp_references or pin.casefold() in open_pins:
            continue
        pin_role = usb_superspeed_pin_function_role(reference, function)
        assigned_nets = nets_by_pin.get(pin.casefold(), frozenset())
        if pin_role is None or len(assigned_nets) != 1:
            continue
        net = next(iter(assigned_nets))
        net_role = usb_superspeed_net_label_role(net)
        if net_role is None or net_role == pin_role:
            continue

        source_evidence = UsbCSuperspeedLaneMismatchEvidence(
            observed=observed,
            pin=pin,
            function=function,
            pin_lane=pin_role[0],
            pin_side=pin_role[1],
            net=net,
            net_lane=net_role[0],
            net_side=net_role[1],
        )
        findings.append(
            UsbCSuperspeedLaneMismatchCandidate.from_source_evidence(
                source_evidence,
                subject=f"{pin}: {function} on {net}",
                message=(
                    f"Pin function identifies {pin_role[0].removeprefix('USB SuperSpeed ')} "
                    f"{pin_role[1]}, but net label {net!r} identifies {net_role[0]} {net_role[1]}. "
                    "Review the endpoint mapping and labels; neither name establishes the intended "
                    "lane assignment or routed connection."
                ),
            )
        )
    return tuple(findings)
