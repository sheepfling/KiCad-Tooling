"""Review return-like labels assigned to native fitted power outputs."""

from __future__ import annotations

from .design_lint_power_candidate_evidence import PowerCandidate
from .design_lint_power_pin_role_evidence import ReturnLikeNetPowerOutputEvidence
from .design_lint_types import Candidate
from .netlist_contract_models import NetlistContract
from .power_output_inventory import fitted_power_outputs_by_net
from .return_nets import is_return_like_net_name


def return_like_net_power_output_candidates(
    observed: NetlistContract,
) -> tuple[Candidate, ...]:
    """Prompt review when a fitted native power output uses a return-like label."""
    sources_by_net = {
        net: pins
        for net, pins in fitted_power_outputs_by_net(observed).items()
        if is_return_like_net_name(net)
    }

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
