"""Review exact polarized-capacitor symbols reversed across named rails."""

from __future__ import annotations

from .casefold_mapping_lookup import casefolded_unique_index
from .component_named_rail_terminal import NamedRailTerminalEvidence
from .component_polarized_capacitor_symbols import polarized_capacitor_terminal_numbers
from .component_rail_potentials import (
    connected_named_net_potential,
    fitted_rail_assignments,
    potential_is_lower,
)
from .design_lint_component_polarity_candidate_evidence import (
    POLARIZED_CAPACITOR_RAIL_ORIENTATION_RULE_ID,
    ComponentPolarityCandidate,
    PolarizedCapacitorRailOrientationEvidence,
)
from .native_pin_evidence import reliable_native_pin_assignments
from .netlist_contract_models import NetlistContract
from .netlist_pin_assignments import (
    assigned_pin_numbers_by_reference,
    connected_pin_net_index,
    native_open_pins,
    netlist_pin_net_assignments,
)

RULE_ID = POLARIZED_CAPACITOR_RAIL_ORIENTATION_RULE_ID


def polarized_capacitors_on_reversed_named_rails(
    observed: NetlistContract,
) -> tuple[ComponentPolarityCandidate, ...]:
    """Prompt when a supported fitted capacitor's pin 1 is clearly below pin 2.

    KiCad's four supported Device:C_Polarized symbols assign pin 1 to the
    positive terminal. This check requires a complete two-pin inventory and
    exactly one distinct net assignment per pin. It compares signed numeric
    rail labels, or a clearly named return against a positive symbolic rail;
    other role conflicts and unresolved potentials are excluded.
    """
    symbols = casefolded_unique_index(observed.component_symbols)
    reliable = reliable_native_pin_assignments(observed)
    fitted = {reference.casefold() for reference in observed.components}
    dnp = {reference.casefold() for reference in observed.dnp_components}
    inventories = {
        reference.casefold(): tuple(number.casefold() for number in numbers)
        for reference, numbers in observed.component_pin_numbers.items()
    }
    functions = {
        pin.casefold(): function.strip() for pin, function in observed.pin_functions.items()
    }
    nets_by_pin = netlist_pin_net_assignments(observed)
    assigned_numbers = assigned_pin_numbers_by_reference(connected_pin_net_index(observed))
    open_pins = native_open_pins(observed)
    rail_assignments = fitted_rail_assignments(observed)

    findings: list[ComponentPolarityCandidate] = []
    for reference, symbol in sorted(
        observed.component_symbols.items(), key=lambda item: (item[0].casefold(), item[0])
    ):
        reference_key = reference.casefold()
        if symbols.get(reference_key) != symbol:
            continue
        if reference_key not in fitted or reference_key in dnp:
            continue

        roles = polarized_capacitor_terminal_numbers(
            symbol,
            inventories.get(reference_key, ()),
        )
        if roles is None or assigned_numbers.get(reference_key) != {"1", "2"}:
            continue

        positive_pin = f"{reference}.{roles.positive}"
        negative_pin = f"{reference}.{roles.negative}"
        if {positive_pin.casefold(), negative_pin.casefold()} & open_pins:
            continue
        if positive_pin.casefold() not in reliable or negative_pin.casefold() not in reliable:
            continue
        positive_nets = nets_by_pin.get(positive_pin.casefold(), ())
        negative_nets = nets_by_pin.get(negative_pin.casefold(), ())
        if len(positive_nets) != 1 or len(negative_nets) != 1:
            continue
        positive_net, negative_net = positive_nets[0], negative_nets[0]
        if positive_net.casefold() == negative_net.casefold():
            continue

        positive_potential = connected_named_net_potential(
            positive_net,
            observed.nets[positive_net],
            functions,
            open_pins,
            rail_assignments,
        )
        negative_potential = connected_named_net_potential(
            negative_net,
            observed.nets[negative_net],
            functions,
            open_pins,
            rail_assignments,
        )
        if (
            positive_potential is None
            or negative_potential is None
            or not potential_is_lower(positive_potential, negative_potential)
        ):
            continue

        findings.append(
            ComponentPolarityCandidate.from_source_evidence(
                PolarizedCapacitorRailOrientationEvidence(
                    observed=observed,
                    reference=reference,
                    symbol=symbol,
                    positive=NamedRailTerminalEvidence(
                        pin=positive_pin,
                        net=positive_net,
                        potential=positive_potential,
                    ),
                    negative=NamedRailTerminalEvidence(
                        pin=negative_pin,
                        net=negative_net,
                        potential=negative_potential,
                    ),
                ),
                subject=f"{reference}: polarized capacitor pin 1 is below pin 2",
                message=(
                    "This supported polarized-capacitor symbol assigns pin 1 to its positive "
                    "terminal, but the connected net has a lower explicitly named potential "
                    "than pin 2. Review the symbol orientation and rail labels. These names "
                    "are review evidence, not proof of actual voltage, polarity, or hardware "
                    "behavior."
                ),
            )
        )
    return tuple(findings)
