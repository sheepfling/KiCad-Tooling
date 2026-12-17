"""Review return-like labels assigned to native fitted power outputs."""

from __future__ import annotations

from .design_lint_power_candidate_evidence import PowerCandidate
from .design_lint_power_pin_role_evidence import ReturnLikeNetPowerOutputEvidence
from .design_lint_types import Candidate
from .netlist_contract_models import NetlistContract
from .netlist_pin_assignments import native_open_pins, netlist_pin_net_index
from .return_nets import is_return_like_net_name


def return_like_net_power_output_candidates(
    observed: NetlistContract,
) -> tuple[Candidate, ...]:
    """Prompt review when a fitted native power output uses a return-like label."""
    dnp = {reference.casefold() for reference in observed.dnp_components}
    assignments_by_pin = netlist_pin_net_index(observed)
    open_pins = native_open_pins(observed)
    sources_by_net: dict[str, list[str]] = {}

    for pin, electrical_type in sorted(
        observed.pin_electrical_types.items(), key=lambda item: item[0].casefold()
    ):
        if (
            electrical_type.casefold() != "power_out"
            or "." not in pin
            or pin.casefold() in open_pins
        ):
            continue
        reference, number = pin.rsplit(".", 1)
        if (
            reference not in observed.components
            or reference.casefold() in dnp
            or number not in observed.component_pin_numbers.get(reference, ())
        ):
            continue
        assigned_nets = assignments_by_pin.get(pin.casefold(), set())
        if len(assigned_nets) != 1:
            continue
        net = next(iter(assigned_nets))
        if is_return_like_net_name(net):
            sources_by_net.setdefault(net, []).append(pin)

    candidates: list[Candidate] = []
    for net, source_pins in sorted(sources_by_net.items(), key=lambda item: item[0].casefold()):
        source = ReturnLikeNetPowerOutputEvidence(
            observed=observed,
            net=net,
            source_pins=tuple(source_pins),
        )
        candidates.append(
            PowerCandidate.from_source_evidence(
                source,
                subject=f"{net}: fitted power output assigned to return-like label",
                message=(
                    "The native netlist assigns one or more fitted component power_out pins to "
                    "a net whose label matches a bounded return/reference name. Review whether "
                    "the label denotes a reference or a generated rail; the label and pin type "
                    "do not establish electrical potential or require a connection."
                ),
            )
        )
    return tuple(candidates)
