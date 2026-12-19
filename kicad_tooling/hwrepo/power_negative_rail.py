"""Review named positive-supply pins assigned to explicitly negative rails."""

from __future__ import annotations

from .casefold_mapping_lookup import casefolded_unique_index
from .connector_identity import power_function_key
from .connector_native_supply_roles import native_connector_supply_key
from .design_lint_power_candidate_evidence import PowerCandidate
from .design_lint_power_pin_role_evidence import NamedSupplyPinNegativeRailEvidence
from .design_lint_types import Candidate
from .native_pin_evidence import reliable_native_pin_assignments
from .netlist_contract_models import NetlistContract
from .power_rails import negative_voltage_rail_key


def positive_supply_pins_on_negative_rails(
    observed: NetlistContract, declared_connectors: tuple[str, ...] = ()
) -> tuple[Candidate, ...]:
    """Prompt review for a named supply pin assigned to a bounded negative rail label."""
    dnp = {reference.casefold() for reference in observed.dnp_components}
    nets_by_pin = reliable_native_pin_assignments(observed)
    functions = casefolded_unique_index(observed.pin_functions)

    candidates: list[PowerCandidate] = []
    for pin, function in sorted(observed.pin_functions.items()):
        if functions.get(pin.casefold()) != function:
            continue
        reference = pin.rsplit(".", 1)[0]
        if reference.startswith("#") or reference.casefold() in dnp:
            continue
        function_key = power_function_key(function) or native_connector_supply_key(
            observed, pin, function, declared_connectors
        )
        net = nets_by_pin.get(pin.casefold())
        if function_key is None or net is None:
            continue
        negative_rail_key = negative_voltage_rail_key(net)
        if negative_rail_key is None:
            continue
        source = NamedSupplyPinNegativeRailEvidence(
            observed=observed,
            pin=pin,
            function=function,
            net=net,
            declared_connectors=declared_connectors,
        )
        candidates.append(
            PowerCandidate.from_source_evidence(
                source,
                subject=f"{pin}: {function} pin assigned to {net}",
                message=(
                    "This named supply pin is assigned to a net whose label has an explicit "
                    "negative-rail form. Review the symbol pinout and the rail naming; "
                    "these names do not prove electrical potential or project intent."
                ),
            )
        )
    return tuple(candidates)
