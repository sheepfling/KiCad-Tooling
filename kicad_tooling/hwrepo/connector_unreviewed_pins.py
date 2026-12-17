"""Retain native evidence for connector pins without a review disposition."""

from collections.abc import Mapping
from collections.abc import Set as AbstractSet

from .connector_coverage_models import ConnectorUnreviewedPinEvidence
from .netlist_contract_models import NetlistContract


def unreviewed_component_pin_evidence(
    observed: NetlistContract,
    reference: str,
    pin_numbers: tuple[str, ...],
    nets_by_pin: Mapping[str, AbstractSet[str]],
) -> tuple[ConnectorUnreviewedPinEvidence, ...]:
    return tuple(
        ConnectorUnreviewedPinEvidence(
            component_pin=f"{reference}.{component_pin_number}",
            symbol_function=observed.pin_functions.get(f"{reference}.{component_pin_number}"),
            electrical_type=observed.pin_electrical_types.get(
                f"{reference}.{component_pin_number}"
            ),
            nets=tuple(sorted(nets_by_pin.get(f"{reference}.{component_pin_number}", ()))),
        )
        for component_pin_number in pin_numbers
    )
