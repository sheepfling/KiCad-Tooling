"""Review mapped supply and return contacts assigned to one native net."""

from __future__ import annotations

from collections import defaultdict

from .connector_coverage import source_matched_connector_pin_evidence
from .connector_coverage_models import ConnectorCoverageReport, ConnectorMappedPinEvidence
from .design_lint_connector_mapped_power_return_evidence import (
    MappedPowerReturnCandidate,
    MappedPowerReturnEvidence,
)
from .named_rail_roles import named_rail_role_clue
from .netlist_contract_models import NetlistContract
from .resistor_paths import positive_power_nets


def mapped_supply_return_shared_net_candidates(
    observed: NetlistContract, coverage: ConnectorCoverageReport | None
) -> tuple[MappedPowerReturnCandidate, ...]:
    """Prompt on explicit role collisions without relying on net names."""
    if coverage is None or coverage.status != "COMPLETE" or not coverage.interface_catalog_sha256:
        return ()
    dnp = {ref.casefold() for ref in observed.dnp_components}
    groups: dict[str, dict[str, list[ConnectorMappedPinEvidence]]] = defaultdict(
        lambda: {"supply": [], "return": []}
    )
    for _, contact in sorted(source_matched_connector_pin_evidence(observed, coverage).items()):
        if (
            contact.role not in {"supply", "return"}
            or contact.unconnected_reason is not None
            or len(contact.nets) != 1
            or contact.component_pin.rpartition(".")[0].casefold() in dnp
        ):
            continue
        groups[contact.nets[0]][contact.role].append(contact)
    recognized = positive_power_nets(observed)
    return tuple(
        MappedPowerReturnCandidate.from_source(
            MappedPowerReturnEvidence(
                observed, coverage, net, tuple(roles["supply"]), tuple(roles["return"])
            )
        )
        for net, roles in sorted(groups.items())
        if roles["supply"]
        and roles["return"]
        and net not in recognized
        and named_rail_role_clue(net) != "return-like"
    )
