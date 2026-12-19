"""Review fitted internal power outputs assigned to the same native net."""

from dataclasses import dataclass

from .connector_identity import connector_candidate_references
from .design_lint_types import Candidate, CandidateEvidenceProjection
from .native_pin_evidence import reliable_native_pin_assignments
from .netlist_contract_models import NetlistContract

RULE_ID = "component.power_outputs_share_net"


@dataclass(frozen=True, slots=True)
class SharedPowerOutputs:
    net: str
    pins: tuple[str, ...]


def shared_power_outputs(
    observed: NetlistContract, declared_connectors: tuple[str, ...] = ()
) -> tuple[SharedPowerOutputs, ...]:
    """Group reliable power outputs from distinct fitted internal components."""
    excluded = {
        ref.casefold()
        for ref in (
            *connector_candidate_references(observed, declared_connectors),
            *observed.dnp_components,
        )
    }
    symbols = {ref.casefold(): symbol for ref, symbol in observed.component_symbols.items()}
    assignments = reliable_native_pin_assignments(observed, exact_net_names=True)
    groups: dict[str, list[str]] = {}
    for pin, kind in observed.pin_electrical_types.items():
        ref, separator, _ = pin.rpartition(".")
        net = assignments.get(pin.casefold())
        if (
            kind.casefold() != "power_out"
            or not separator
            or ref.startswith("#")
            or ref.casefold() in excluded
            or ref.casefold() not in symbols
            or symbols[ref.casefold()].casefold().startswith("power:")
            or net is None
        ):
            continue
        groups.setdefault(net, []).append(pin)
    return tuple(
        SharedPowerOutputs(net, tuple(sorted(pins)))
        for net, pins in sorted(groups.items())
        if len({pin.rpartition(".")[0].casefold() for pin in pins}) >= 2
    )


def project_shared_power_outputs(source: SharedPowerOutputs) -> CandidateEvidenceProjection:
    return CandidateEvidenceProjection(RULE_ID, {"net": (source.net,), "outputs": source.pins})


@dataclass(frozen=True, slots=True)
class SharedPowerOutputsCandidate(Candidate):
    observed: NetlistContract
    declared_connectors: tuple[str, ...]
    source: SharedPowerOutputs

    def __post_init__(self) -> None:
        Candidate.__post_init__(self)
        projection = project_shared_power_outputs(self.source)
        if (
            self.source not in shared_power_outputs(self.observed, self.declared_connectors)
            or self.rule_id != projection.rule_id
            or self.evidence != projection.evidence
        ):
            raise ValueError("Shared power outputs must match native source evidence")


def shared_power_output_candidates(
    observed: NetlistContract, declared_connectors: tuple[str, ...] = ()
) -> tuple[SharedPowerOutputsCandidate, ...]:
    return tuple(
        SharedPowerOutputsCandidate(
            RULE_ID,
            f"{source.net}: multiple fitted power outputs",
            "Distinct fitted components declare power outputs on one net. Review source "
            "parallel operation, arbitration or isolation. Native pin types do not establish "
            "whether the outputs can safely share a rail.",
            project_shared_power_outputs(source).evidence,
            observed,
            declared_connectors,
            source,
        )
        for source in shared_power_outputs(observed, declared_connectors)
    )
