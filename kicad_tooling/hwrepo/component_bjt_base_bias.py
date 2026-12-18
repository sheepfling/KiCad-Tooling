"""Review supported BJT bases without a visible direct emitter-bias resistor."""

from __future__ import annotations

from .casefold_mapping_lookup import casefolded_unique_index
from .component_bjt_symbols import basic_bjt_role_numbers
from .component_pin_types import fitted_output_pins_on_net
from .design_lint_bjt_base_candidate_evidence import (
    BJT_BASE_WITHOUT_EMITTER_BIAS_RULE_ID,
    BjtBaseBiasEvidence,
    BjtBaseCandidate,
)
from .design_lint_types import Candidate
from .native_pin_evidence import reliable_native_pin_assignments
from .netlist_contract_models import NetlistContract
from .resistor_paths import direct_resistors

RULE_ID = BJT_BASE_WITHOUT_EMITTER_BIAS_RULE_ID


def bjts_without_visible_emitter_bias(observed: NetlistContract) -> tuple[Candidate, ...]:
    """Prompt when a connected supported BJT base lacks a direct base-emitter resistor.

    This is an opt-in review question about a possible off-state path. A driven
    base can be intentional without an external emitter resistor, so the rule
    never makes that relationship a default requirement.
    """
    fitted = {reference.casefold() for reference in observed.components}
    dnp = {reference.casefold() for reference in observed.dnp_components}
    inventories = casefolded_unique_index(observed.component_pin_numbers)
    symbols = casefolded_unique_index(observed.component_symbols)
    assignments = reliable_native_pin_assignments(observed)
    functions = {
        pin.casefold(): value.strip().casefold()
        for pin, value in observed.pin_functions.items()
        if value.strip()
    }
    net_members: dict[str, tuple[str, tuple[str, ...]]] = {}
    ambiguous_net_keys: set[str] = set()
    for net, pins in observed.nets.items():
        key = net.casefold()
        if key in net_members:
            ambiguous_net_keys.add(key)
        else:
            net_members[key] = (net, tuple(pins))

    resistor_pairs = {
        frozenset((item.first_net.casefold(), item.second_net.casefold()))
        for item in direct_resistors(observed)
    }
    findings: list[Candidate] = []
    for reference, symbol in sorted(
        observed.component_symbols.items(), key=lambda item: (item[0].casefold(), item[0])
    ):
        reference_key = reference.casefold()
        if (
            reference_key not in fitted
            or reference_key in dnp
            or symbols.get(reference_key) != symbol
        ):
            continue
        role_numbers = basic_bjt_role_numbers(
            reference,
            symbol,
            inventories.get(reference_key, ()),
            functions,
        )
        if role_numbers is None:
            continue

        base_pin = f"{reference}.{role_numbers.base}"
        emitter_pin = f"{reference}.{role_numbers.emitter}"
        base_net = assignments.get(base_pin.casefold())
        emitter_net = assignments.get(emitter_pin.casefold())
        if base_net is None or emitter_net is None:
            continue
        base_key, emitter_key = base_net.casefold(), emitter_net.casefold()
        if base_key == emitter_key or frozenset((base_key, emitter_key)) in resistor_pairs:
            continue
        if base_key in ambiguous_net_keys:
            continue

        _, assigned_base_pins = net_members.get(base_key, (base_net, ()))
        peers = tuple(
            sorted(
                (
                    pin
                    for pin in assigned_base_pins
                    if pin.casefold() != base_pin.casefold()
                    and assignments.get(pin.casefold()) == base_net
                    and "." in pin
                    and pin.rsplit(".", 1)[0].casefold() in fitted
                    and pin.rsplit(".", 1)[0].casefold() not in dnp
                ),
                key=str.casefold,
            )
        )
        if not peers:
            continue
        if fitted_output_pins_on_net(observed, base_net, excluded_references=(reference,)):
            # The direct-drive rule owns the higher-specificity output-pin case.
            continue

        findings.append(
            BjtBaseCandidate.from_source_evidence(
                BjtBaseBiasEvidence(
                    observed=observed,
                    reference=reference,
                    symbol=symbol,
                    base_pin=base_pin,
                    base_net=base_net,
                    emitter_pin=emitter_pin,
                    emitter_net=emitter_net,
                    fitted_base_net_peers=peers,
                ),
                subject=f"{base_pin}: BJT base has no visible base-emitter bias resistor",
                message=(
                    "This fitted, supported BJT base has a fitted peer but no recognized nonzero "
                    "two-terminal resistor directly between its base and emitter nets. Review "
                    "whether the intended drive source leaves the base defined when disabled or "
                    "unpowered. Active drive, internal bias, or another topology can be valid; "
                    "this prompt does not establish that a resistor is required or adequate."
                ),
            )
        )
    return tuple(findings)
