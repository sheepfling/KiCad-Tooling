"""Review supported BJT bases directly connected to output-capable pins."""

from __future__ import annotations

from .casefold_mapping_lookup import casefolded_unique_index
from .component_bjt_symbols import basic_bjt_role_numbers
from .component_pin_types import fitted_output_pins_on_net
from .design_lint_bjt_base_candidate_evidence import (
    BJT_BASE_DIRECT_DRIVE_RULE_ID,
    BjtBaseCandidate,
    BjtBaseDirectDriveEvidence,
)
from .design_lint_types import Candidate
from .native_pin_evidence import reliable_native_pin_assignments
from .netlist_contract_models import NetlistContract

RULE_ID = BJT_BASE_DIRECT_DRIVE_RULE_ID


def bjts_with_direct_output_base_drive(
    observed: NetlistContract,
) -> tuple[Candidate, ...]:
    """Review exact basic BJT symbols whose base shares a net with an output pin.

    A shared native net has no intervening series resistor between the output
    pin and BJT base. This remains a review prompt because a driver may limit
    current internally or the topology may intentionally omit an external part.
    """
    fitted = {reference.casefold() for reference in observed.components}
    dnp = {reference.casefold() for reference in observed.dnp_components}
    inventories = casefolded_unique_index(observed.component_pin_numbers)
    symbols = casefolded_unique_index(observed.component_symbols)
    assignments = reliable_native_pin_assignments(observed)
    functions = {
        pin.casefold(): function.strip().casefold()
        for pin, function in observed.pin_functions.items()
        if function.strip()
    }

    findings: list[Candidate] = []
    for reference, symbol in sorted(
        observed.component_symbols.items(), key=lambda item: (item[0].casefold(), item[0])
    ):
        reference_key = reference.casefold()
        pin_numbers = inventories.get(reference_key, ())
        if (
            reference_key not in fitted
            or reference_key in dnp
            or symbols.get(reference_key) != symbol
        ):
            continue
        role_to_number = basic_bjt_role_numbers(reference, symbol, pin_numbers, functions)
        if role_to_number is None:
            continue

        base_pin = f"{reference}.{role_to_number.base}"
        base_net = assignments.get(base_pin.casefold())
        if base_net is None:
            continue
        output_peers = fitted_output_pins_on_net(
            observed, base_net, excluded_references=(reference,)
        )
        if not output_peers:
            continue

        findings.append(
            BjtBaseCandidate.from_source_evidence(
                BjtBaseDirectDriveEvidence(
                    observed=observed,
                    reference=reference,
                    symbol=symbol,
                    base_pin=base_pin,
                    base_net=base_net,
                    output_peers=output_peers,
                ),
                subject=f"{base_pin}: BJT base directly shares a net with an output-capable pin",
                message=(
                    "The native netlist assigns the BJT base and output-capable pin to the same "
                    "net, with no intervening series resistor between them. Review whether the "
                    "driver provides intentional current limiting and whether the BJT base-current "
                    "requirement is met. This prompt does not establish a required resistor, "
                    "current limit, safe operating point, or physical path."
                ),
            )
        )
    return tuple(findings)
