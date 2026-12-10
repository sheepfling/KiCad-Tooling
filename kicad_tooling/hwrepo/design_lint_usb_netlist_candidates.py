"""Coordinate USB 2.0 data checks that consume only the normalized netlist."""

from __future__ import annotations

from dataclasses import dataclass

from .design_lint_interfaces_usb_data_polarity import usb_data_polarity_label_candidates
from .design_lint_rule_types import DesignLintRuleId
from .design_lint_types import Candidate
from .design_lint_unconnected_interface_candidate_evidence import (
    UnconnectedInterfaceCandidate,
)
from .model_primitives import Digest
from .netlist_contract_models import NetlistContract
from .usb_data_same_net import usb_data_same_net_candidates
from .usb_unconnected_data import unconnected_usb_data_pins

USB_NETLIST_RULE_IDS: frozenset[DesignLintRuleId] = frozenset(
    {
        "bus.usb_data_polarity_label_mismatch",
        "bus.usb_dp_dm_same_net",
        "bus.usb_unconnected_data_pin",
    }
)


@dataclass(frozen=True, slots=True)
class UsbNetlistCandidateInputs:
    """Source and digest shared by USB checks with no authored-map dependency."""

    observed: NetlistContract
    netlist_sha256: Digest | None = None


def usb_unconnected_data_candidates(
    inputs: UsbNetlistCandidateInputs,
) -> tuple[Candidate, ...]:
    """Translate the USB open-pin observation through its canonical evidence owner."""
    found: list[Candidate] = []
    for pin in unconnected_usb_data_pins(inputs.observed):
        side = "D+" if pin.side == "positive" else "D−"
        paired_side = "D−" if pin.side == "positive" else "D+"
        port = f" port {pin.port_index}" if pin.port_index is not None else ""
        found.append(
            UnconnectedInterfaceCandidate.from_source_evidence(
                source_evidence=pin,
                subject=f"{pin.pin}: {pin.function}",
                message=(
                    f"This native USB 2.0 {side}{port} data pin has no net assignment while its "
                    f"paired {paired_side} pin {pin.paired_pin} is assigned to {pin.paired_net}. "
                    "Review whether the interface is intentionally partial or a connection is "
                    "missing. The pin functions do not establish bus membership or PCB routing."
                ),
            )
        )
    return tuple(found)


def usb_netlist_candidates(inputs: UsbNetlistCandidateInputs) -> tuple[Candidate, ...]:
    """Run the USB 2.0 signal checks whose complete inputs are in the netlist."""
    candidates = (
        *usb_data_polarity_label_candidates(inputs.observed),
        *usb_data_same_net_candidates(
            inputs.observed,
            netlist_sha256=inputs.netlist_sha256,
        ),
        *usb_unconnected_data_candidates(inputs),
    )
    return tuple(
        sorted(
            candidates,
            key=lambda item: (item.rule_id, item.subject.casefold(), item.subject),
        )
    )
