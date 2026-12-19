"""Review native signal drivers on named supply-input nets."""

from dataclasses import dataclass

from .connector_identity import connector_candidate_references, power_function_key
from .design_lint_types import Candidate, CandidateEvidenceProjection
from .native_pin_evidence import reliable_native_pin_assignments
from .netlist_contract_models import NetlistContract

RULE_ID = "component.power_input_on_signal_driver"
_SIGNAL_DRIVERS = frozenset({"output", "tri_state", "open_collector", "open_emitter"})


@dataclass(frozen=True, slots=True)
class SupplySignalDriver:
    net: str
    supply_inputs: tuple[str, ...]
    signal_drivers: tuple[str, ...]


def supply_signal_drivers(
    observed: NetlistContract, declared_connectors: tuple[str, ...] = ()
) -> tuple[SupplySignalDriver, ...]:
    """Find explicit supply inputs and signal outputs on one reliable native net."""
    excluded = {
        ref.casefold()
        for ref in (
            *connector_candidate_references(observed, declared_connectors),
            *observed.dnp_components,
        )
    }
    symbols = {ref.casefold(): symbol for ref, symbol in observed.component_symbols.items()}
    assignments = reliable_native_pin_assignments(observed, exact_net_names=True)
    groups: dict[str, dict[str, list[str]]] = {}
    for pin, kind in observed.pin_electrical_types.items():
        ref = pin.rpartition(".")[0].casefold()
        net = assignments.get(pin.casefold())
        if (
            not ref
            or ref.startswith("#")
            or ref in excluded
            or ref not in symbols
            or symbols[ref].casefold().startswith("power:")
            or net is None
        ):
            continue
        role = (
            "supply"
            if kind.casefold() == "power_in"
            and power_function_key(observed.pin_functions.get(pin, "")) is not None
            else "signal"
            if kind.casefold() in _SIGNAL_DRIVERS
            else None
        )
        if role:
            groups.setdefault(net, {"supply": [], "signal": []})[role].append(pin)
    return tuple(
        SupplySignalDriver(net, tuple(sorted(roles["supply"])), tuple(sorted(roles["signal"])))
        for net, roles in sorted(groups.items())
        if roles["supply"]
        and roles["signal"]
        and any(
            a.rpartition(".")[0].casefold() != b.rpartition(".")[0].casefold()
            for a in roles["supply"]
            for b in roles["signal"]
        )
    )


def project_supply_signal_driver(source: SupplySignalDriver) -> CandidateEvidenceProjection:
    return CandidateEvidenceProjection(
        RULE_ID,
        {
            "net": (source.net,),
            "supply_inputs": source.supply_inputs,
            "signal_drivers": source.signal_drivers,
        },
    )


@dataclass(frozen=True, slots=True)
class SupplySignalDriverCandidate(Candidate):
    observed: NetlistContract
    declared_connectors: tuple[str, ...]
    source: SupplySignalDriver

    def __post_init__(self) -> None:
        Candidate.__post_init__(self)
        projection = project_supply_signal_driver(self.source)
        if (
            self.source not in supply_signal_drivers(self.observed, self.declared_connectors)
            or self.rule_id != projection.rule_id
            or self.evidence != projection.evidence
        ):
            raise ValueError("Supply signal driver must match native source evidence")


def supply_signal_driver_candidates(
    observed: NetlistContract, declared_connectors: tuple[str, ...] = ()
) -> tuple[SupplySignalDriverCandidate, ...]:
    return tuple(
        SupplySignalDriverCandidate(
            RULE_ID,
            f"{source.net}: signal driver on supply input net",
            "A named supply input shares a net with a native signal output on another component. Review the pinout and supply intent.",
            project_supply_signal_driver(source).evidence,
            observed,
            declared_connectors,
            source,
        )
        for source in supply_signal_drivers(observed, declared_connectors)
    )
