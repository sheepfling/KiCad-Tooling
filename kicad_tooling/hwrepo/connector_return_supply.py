"""Identify connector return pins assigned to recognized positive rails."""

from __future__ import annotations

from .connector_coverage import source_matched_connector_pin_evidence
from .connector_coverage_models import ConnectorCoverageReport
from .connector_identity import (
    connector_candidate_references,
    is_shield_function,
)
from .connector_return_positive_rail_candidate_evidence import (
    ConnectorReturnPositiveRailCandidate,
    ConnectorReturnPositiveRailSource,
    connector_return_positive_rail_role,
)
from .model_primitives import Digest
from .netlist_contract_models import NetlistContract
from .netlist_pin_assignments import netlist_exact_pin_net_index
from .resistor_paths import positive_power_nets


def return_pin_positive_rail_candidates(
    observed: NetlistContract,
    *,
    connector_coverage: ConnectorCoverageReport | None = None,
    reviewed_connector_references: tuple[str, ...] = (),
    netlist_sha256: Digest | None = None,
) -> tuple[ConnectorReturnPositiveRailCandidate, ...]:
    """Review connected return-role connector pins assigned to a recognized positive rail."""
    mapped_pins = source_matched_connector_pin_evidence(observed, connector_coverage)
    mapped_references = tuple(pin.rsplit(".", 1)[0] for pin in mapped_pins)
    connector_references = {
        reference.casefold()
        for reference in connector_candidate_references(
            observed,
            (*reviewed_connector_references, *mapped_references),
        )
    }
    dnp_references = {reference.casefold() for reference in observed.dnp_components}
    positive_nets = positive_power_nets(observed)
    nets_by_pin = netlist_exact_pin_net_index(observed)

    findings: list[ConnectorReturnPositiveRailCandidate] = []
    for pin in sorted(set(observed.pin_functions) | set(mapped_pins)):
        reference = pin.rsplit(".", 1)[0]
        if reference.casefold() not in connector_references:
            continue
        if reference.casefold() in dnp_references:
            continue

        function = observed.pin_functions.get(pin)
        if is_shield_function(function or ""):
            continue
        mapped = mapped_pins.get(pin)
        role = connector_return_positive_rail_role(function, mapped)
        if role is None:
            continue

        assigned_nets = tuple(sorted(nets_by_pin.get(pin, ())))
        if len(assigned_nets) != 1:
            continue
        net = assigned_nets[0]
        if net not in positive_nets:
            continue

        findings.append(
            ConnectorReturnPositiveRailCandidate.from_source_evidence(
                ConnectorReturnPositiveRailSource(
                    observed=observed,
                    connector_coverage=connector_coverage,
                    reviewed_connector_references=reviewed_connector_references,
                    netlist_sha256=netlist_sha256,
                    pin=pin,
                    assigned_net=net,
                    role=role,
                ),
            )
        )
    return tuple(findings)
