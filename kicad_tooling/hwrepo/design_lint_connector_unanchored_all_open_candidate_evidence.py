"""Typed evidence for unanchored all-open generic connector peer pins."""

from __future__ import annotations

from dataclasses import dataclass

from .connector_identity import pin_function_is_generic
from .connector_peer_pin_types import GENERIC_CONNECTOR_PEER_PIN_TYPES
from .design_lint_types import Candidate, CandidateEvidenceProjection
from .native_pin_evidence import unreliable_assigned_native_pins
from .netlist_contract_models import NetlistContract
from .netlist_pin_assignments import connected_pin_net_index

UNANCHORED_ALL_OPEN_RULE_ID = "connector.generic_peer_pin_all_open_unanchored"


@dataclass(frozen=True, slots=True)
class UnanchoredPeerOpenPin:
    """One open contact in the exact-symbol peer set."""

    pin: str
    assignments: tuple[str, ...]
    pin_function: str | None
    pin_electrical_type: str


def unanchored_peer_assignment_context(
    observed: NetlistContract,
    references: tuple[str, ...],
    pin_numbers: tuple[str, ...],
    open_pin_number: str,
) -> tuple[str, ...]:
    """Describe assigned peer contacts that do not form a common-net anchor."""
    nets_by_pin = connected_pin_net_index(observed)
    displays: list[str] = []
    for number in pin_numbers:
        if number.casefold() == open_pin_number.casefold():
            continue
        assignments = tuple(
            (
                f"{reference}.{number}",
                tuple(
                    sorted(
                        nets_by_pin.get(f"{reference}.{number}".casefold(), set()),
                        key=lambda item: (item.casefold(), item),
                    )
                ),
            )
            for reference in references
        )
        if not any(nets for _pin, nets in assignments):
            continue
        displays.append(
            f"{number}: "
            + "; ".join(
                f"{pin} -> {', '.join(nets) if nets else '<open>'}" for pin, nets in assignments
            )
        )
    return tuple(displays)


@dataclass(frozen=True, slots=True)
class UnanchoredAllOpenPeerPinEvidence:
    """Current netlist evidence for one generic contact open on every exact peer."""

    observed: NetlistContract
    symbol: str
    pin_number: str
    pin_electrical_type: str
    open_pins: tuple[UnanchoredPeerOpenPin, ...]
    comparison_context: tuple[str, ...]
    peer_assignment_group: str | None = None
    peer_assignment_basis: tuple[str, ...] = ()

    def __post_init__(self) -> None:
        if not self.symbol or not self.pin_number or not self.pin_electrical_type:
            raise ValueError("Unanchored peer evidence requires exact symbol and pin metadata")
        if self.pin_electrical_type != self.pin_electrical_type.strip().casefold():
            raise ValueError("Connector pin electrical type must be normalized")
        if self.pin_electrical_type not in GENERIC_CONNECTOR_PEER_PIN_TYPES:
            raise ValueError("Unanchored peer evidence requires a supported generic pin type")
        if len(self.open_pins) < 2:
            raise ValueError("Unanchored all-open evidence requires at least two peer pins")

        pins = tuple(item.pin for item in self.open_pins)
        if pins != tuple(sorted(pins, key=lambda item: (item.casefold(), item))):
            raise ValueError("Unanchored peer pins must be ordered deterministically")
        if len({pin.casefold() for pin in pins}) != len(pins):
            raise ValueError("Unanchored peer evidence cannot repeat a native pin")
        if any(item.assignments for item in self.open_pins):
            raise ValueError("Every unanchored peer target pin must remain open")

        references = tuple(pin.rpartition(".")[0] for pin in pins)
        if any(not reference for reference in references):
            raise ValueError("Unanchored peer pins must retain a component reference")
        if any(pin.rpartition(".")[2].casefold() != self.pin_number.casefold() for pin in pins):
            raise ValueError("Unanchored peer pins must use one exact native pin number")

        components = {reference.casefold(): reference for reference in self.observed.components}
        symbols = {
            reference.casefold(): value
            for reference, value in self.observed.component_symbols.items()
        }
        inventories = {
            reference.casefold(): tuple(numbers)
            for reference, numbers in self.observed.component_pin_numbers.items()
        }
        dnp = {reference.casefold() for reference in self.observed.dnp_components}
        functions = {pin.casefold(): value for pin, value in self.observed.pin_functions.items()}
        types = {
            pin.casefold(): value.strip().casefold()
            for pin, value in self.observed.pin_electrical_types.items()
        }
        nets_by_pin = connected_pin_net_index(self.observed)
        unreliable = unreliable_assigned_native_pins(self.observed)
        inventory_sets = {
            frozenset(number.casefold() for number in inventories.get(reference.casefold(), ()))
            for reference in references
        }
        if (
            len(inventory_sets) != 1
            or any(not inventory for inventory in inventory_sets)
            or len(next(iter(inventory_sets))) != len(inventories.get(references[0].casefold(), ()))
        ):
            raise ValueError("Unanchored peers require complete identical pin inventories")
        pin_numbers = tuple(
            sorted(next(iter(inventory_sets)), key=lambda item: (item.casefold(), item))
        )

        function_signatures: set[str] = set()
        for peer_pin, reference in zip(self.open_pins, references, strict=True):
            reference_key = reference.casefold()
            pin_key = peer_pin.pin.casefold()
            if reference_key not in components or reference_key in dnp:
                raise ValueError("Unanchored peer evidence requires fitted components")
            if symbols.get(reference_key, "").casefold() != self.symbol.casefold():
                raise ValueError("Unanchored peers must retain one exact native symbol")
            if not any(
                number.casefold() == self.pin_number.casefold()
                for number in inventories[reference_key]
            ):
                raise ValueError("Unanchored peer pin must exist in the native inventory")
            if nets_by_pin.get(pin_key, set()):
                raise ValueError("Every unanchored peer target pin must remain open")
            if functions.get(pin_key) != peer_pin.pin_function or not pin_function_is_generic(
                peer_pin.pin_function
            ):
                raise ValueError("Unanchored peer pin function must remain generic and current")
            if types.get(pin_key) != peer_pin.pin_electrical_type:
                raise ValueError("Unanchored peer pin type must match the current netlist")
            if peer_pin.pin_electrical_type != self.pin_electrical_type:
                raise ValueError("Unanchored peer pin types must match across peers")
            function_signatures.add(
                " ".join((peer_pin.pin_function or "").strip().casefold().split())
            )
        if len(function_signatures) != 1:
            raise ValueError("Unanchored peers require matching generic pin functions")

        for number in pin_numbers:
            if any(f"{reference}.{number}".casefold() in unreliable for reference in references):
                raise ValueError("Unanchored peer context requires reliable native assignments")
            if number == self.pin_number.casefold():
                continue
            assignments = tuple(
                frozenset(nets_by_pin.get(f"{reference}.{number}".casefold(), set()))
                for reference in references
            )
            if assignments and len(set(assignments)) == 1 and len(assignments[0]) == 1:
                raise ValueError("Unanchored all-open evidence cannot have a common peer anchor")

        expected_context = unanchored_peer_assignment_context(
            self.observed,
            references,
            tuple(
                next(
                    original
                    for original in inventories[references[0].casefold()]
                    if original.casefold() == number
                )
                for number in pin_numbers
            ),
            self.pin_number,
        )
        if self.comparison_context != expected_context:
            raise ValueError(
                "Unanchored peer comparison context must match current net assignments"
            )
        if self.peer_assignment_group is None:
            if self.peer_assignment_basis:
                raise ValueError("Unscoped peers cannot retain comparison-group evidence")
        elif not self.peer_assignment_basis:
            raise ValueError("Scoped peers require their reviewed comparison basis")


def project_unanchored_all_open_peer_pin_evidence(
    source: UnanchoredAllOpenPeerPinEvidence,
) -> CandidateEvidenceProjection:
    """Project the open-pin and divergent-peer evidence into stable fields."""
    evidence: dict[str, tuple[str, ...]] = {item.pin: item.assignments for item in source.open_pins}
    evidence.update(
        {
            "symbol": (source.symbol,),
            "pin_number": (source.pin_number,),
            "peer_assignment_context": source.comparison_context,
        }
    )
    if source.pin_electrical_type != "passive":
        evidence["pin_electrical_type"] = (source.pin_electrical_type,)
    if source.peer_assignment_group is not None:
        evidence["peer_assignment_group"] = (source.peer_assignment_group,)
        evidence["peer_assignment_basis"] = source.peer_assignment_basis
    return CandidateEvidenceProjection(rule_id=UNANCHORED_ALL_OPEN_RULE_ID, evidence=evidence)


@dataclass(frozen=True, slots=True)
class UnanchoredAllOpenPeerPinCandidate(Candidate):
    """Finding projected from current exact-symbol peer evidence."""

    source_evidence: UnanchoredAllOpenPeerPinEvidence

    @classmethod
    def from_source_evidence(
        cls,
        source_evidence: UnanchoredAllOpenPeerPinEvidence,
    ) -> UnanchoredAllOpenPeerPinCandidate:
        projection = project_unanchored_all_open_peer_pin_evidence(source_evidence)
        return cls(
            rule_id=projection.rule_id,
            subject=(
                f"{source_evidence.symbol} pin {source_evidence.pin_number}: "
                "generic peer contact is open everywhere without a shared anchor"
            ),
            message=(
                "This generic connector contact is unassigned on every fitted instance of the "
                "same native symbol. Other assigned pins do not provide one common-net anchor "
                "across these peers. Review the connector pinout for an intentionally unused "
                "contact or a missing connection; symbol similarity and separate assignments "
                "do not establish that the contact should connect or that any nets should be joined."
            ),
            evidence=projection.evidence,
            source_evidence=source_evidence,
        )

    def __post_init__(self) -> None:
        Candidate.__post_init__(self)
        projection = project_unanchored_all_open_peer_pin_evidence(self.source_evidence)
        if self.rule_id != projection.rule_id or self.evidence != projection.evidence:
            raise ValueError("Unanchored peer candidate must match its typed source projection")
