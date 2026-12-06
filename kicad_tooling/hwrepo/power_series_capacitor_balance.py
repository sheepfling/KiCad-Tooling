"""Screen large capacitor series chains for missing visible passive shunts."""

from __future__ import annotations

from collections import defaultdict
from dataclasses import dataclass
from decimal import Decimal

from .capacitance_values import parse_capacitance_pf
from .capacitor_symbols import is_capacitor_symbol
from .casefold_mapping_lookup import lookup_unique_casefold
from .netlist_contract_models import NetlistContract
from .netlist_pin_assignments import netlist_pin_net_index
from .resistor_paths import direct_resistors

MINIMUM_STORAGE_CAPACITANCE_PF = Decimal(100000000000)  # 100 mF screening threshold


@dataclass(frozen=True, slots=True)
class SeriesCapacitorCell:
    """One exactly inventoried, high-capacitance component and its two nets."""

    reference: str
    first_net: str
    second_net: str
    capacitance_pf: Decimal

    def __post_init__(self) -> None:
        if self.first_net.casefold() == self.second_net.casefold():
            raise ValueError("Series capacitor cells require two distinct nets")
        if self.capacitance_pf < MINIMUM_STORAGE_CAPACITANCE_PF:
            raise ValueError("Series capacitor cells must meet the explicit value threshold")


@dataclass(frozen=True, slots=True)
class SeriesCapacitorBalanceReview:
    """Source-bound evidence for one simple series chain with an unshunted cell."""

    cells: tuple[SeriesCapacitorCell, ...]
    stack_nets: tuple[str, ...]
    cells_without_visible_shunts: tuple[str, ...]
    shunts_by_cell: tuple[tuple[str, tuple[str, ...]], ...]


def _large_capacitor_cells(observed: NetlistContract) -> tuple[SeriesCapacitorCell, ...]:
    dnp = {reference.casefold() for reference in observed.dnp_components}
    pin_net_index = netlist_pin_net_index(observed)
    cells: list[SeriesCapacitorCell] = []
    for reference, component in sorted(
        observed.components.items(), key=lambda item: (item[0].casefold(), item[0])
    ):
        if reference.casefold() in dnp:
            continue
        symbol = lookup_unique_casefold(observed.component_symbols, reference)
        if symbol is None or not is_capacitor_symbol(symbol):
            continue
        capacitance_pf = parse_capacitance_pf(component.value)
        if capacitance_pf is None or capacitance_pf < MINIMUM_STORAGE_CAPACITANCE_PF:
            continue
        pin_numbers = lookup_unique_casefold(observed.component_pin_numbers, reference)
        if pin_numbers is None or len(pin_numbers) != 2:
            continue
        normalized_numbers = tuple(str(number) for number in pin_numbers)
        if len({number.casefold() for number in normalized_numbers}) != 2:
            continue
        pin_nets = tuple(
            tuple(
                sorted(
                    pin_net_index.get(f"{reference}.{number}".casefold(), ()),
                    key=lambda net: (net.casefold(), net),
                )
            )
            for number in normalized_numbers
        )
        if any(len(nets) != 1 for nets in pin_nets):
            continue
        nets = tuple(nets_for_pin[0] for nets_for_pin in pin_nets)
        if nets[0].casefold() == nets[1].casefold():
            continue
        first_net, second_net = sorted(nets, key=lambda item: (item.casefold(), item))
        cells.append(
            SeriesCapacitorCell(
                reference=reference,
                first_net=first_net,
                second_net=second_net,
                capacitance_pf=capacitance_pf,
            )
        )
    return tuple(cells)


def _series_chains(
    cells: tuple[SeriesCapacitorCell, ...],
) -> tuple[tuple[tuple[SeriesCapacitorCell, ...], tuple[str, ...]], ...]:
    cells_by_key = {cell.reference.casefold(): cell for cell in cells}
    net_names: dict[str, str] = {}
    references_by_net: dict[str, list[str]] = defaultdict(list)
    for cell in cells:
        for net in (cell.first_net, cell.second_net):
            key = net.casefold()
            net_names.setdefault(key, net)
            references_by_net[key].append(cell.reference.casefold())

    remaining = set(cells_by_key)
    chains: list[tuple[tuple[SeriesCapacitorCell, ...], tuple[str, ...]]] = []
    while remaining:
        seed = min(remaining)
        pending = [seed]
        component: set[str] = set()
        while pending:
            reference = pending.pop()
            if reference in component:
                continue
            component.add(reference)
            cell = cells_by_key[reference]
            for net in (cell.first_net, cell.second_net):
                pending.extend(
                    neighbor
                    for neighbor in references_by_net[net.casefold()]
                    if neighbor not in component
                )
        remaining.difference_update(component)
        if len(component) < 2:
            continue

        degree: dict[str, int] = defaultdict(int)
        references_by_component_net: dict[str, list[str]] = defaultdict(list)
        for reference in component:
            cell = cells_by_key[reference]
            for net in (cell.first_net, cell.second_net):
                key = net.casefold()
                degree[key] += 1
                references_by_component_net[key].append(reference)
        endpoints = sorted(
            (net for net, count in degree.items() if count == 1),
            key=lambda item: (item, net_names[item]),
        )
        if len(endpoints) != 2 or any(count > 2 for count in degree.values()):
            continue

        ordered_references: list[str] = []
        ordered_nets = [net_names[endpoints[0]]]
        used: set[str] = set()
        current_net = endpoints[0]
        while len(ordered_references) < len(component):
            next_references = sorted(
                reference
                for reference in references_by_component_net[current_net]
                if reference not in used
            )
            if len(next_references) != 1:
                break
            reference = next_references[0]
            cell = cells_by_key[reference]
            next_net = (
                cell.second_net.casefold()
                if cell.first_net.casefold() == current_net
                else cell.first_net.casefold()
            )
            if next_net in {net.casefold() for net in ordered_nets}:
                break
            used.add(reference)
            ordered_references.append(reference)
            ordered_nets.append(net_names[next_net])
            current_net = next_net
        if used != component or current_net != endpoints[1]:
            continue
        chains.append(
            (
                tuple(cells_by_key[reference] for reference in ordered_references),
                tuple(ordered_nets),
            )
        )
    return tuple(
        sorted(
            chains,
            key=lambda item: tuple((cell.reference.casefold(), cell.reference) for cell in item[0]),
        )
    )


def _visible_shunts_by_net_pair(observed: NetlistContract) -> dict[frozenset[str], tuple[str, ...]]:
    shunts: dict[frozenset[str], list[str]] = defaultdict(list)
    for resistor in direct_resistors(observed, include_device_r_symbol=True):
        shunts[frozenset((resistor.first_net.casefold(), resistor.second_net.casefold()))].append(
            resistor.reference
        )
    return {
        pair: tuple(sorted(references, key=lambda item: (item.casefold(), item)))
        for pair, references in shunts.items()
    }


def series_capacitor_balance_reviews(
    observed: NetlistContract,
) -> tuple[SeriesCapacitorBalanceReview, ...]:
    """Find simple high-capacitance series chains lacking a visible resistor per cell.

    This is an opt-in review heuristic. It requires complete native two-pin
    inventory and explicit values of at least 100 mF. It screens only simple
    capacitor-chain graphs; it neither identifies EDLC technology nor
    evaluates active or module-integrated balancing.
    """
    shunts_by_pair = _visible_shunts_by_net_pair(observed)
    reviews: list[SeriesCapacitorBalanceReview] = []
    for cells, stack_nets in _series_chains(_large_capacitor_cells(observed)):
        shunts_by_cell = tuple(
            (
                cell.reference,
                shunts_by_pair.get(
                    frozenset((cell.first_net.casefold(), cell.second_net.casefold())),
                    (),
                ),
            )
            for cell in cells
        )
        unshunted = tuple(reference for reference, shunts in shunts_by_cell if not shunts)
        if not unshunted:
            continue
        reviews.append(
            SeriesCapacitorBalanceReview(
                cells=cells,
                stack_nets=stack_nets,
                cells_without_visible_shunts=unshunted,
                shunts_by_cell=shunts_by_cell,
            )
        )
    return tuple(reviews)
