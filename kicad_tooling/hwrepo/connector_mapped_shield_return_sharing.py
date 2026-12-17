"""Review mapped shield and return contacts sharing an unclassified net."""

from collections import defaultdict

from .connector_coverage import source_matched_connector_pin_evidence
from .connector_coverage_models import ConnectorCoverageReport, ConnectorMappedPinEvidence
from .design_lint_connector_mapped_shield_return_evidence import (
    MappedShieldReturnCandidate,
    MappedShieldReturnEvidence,
)
from .named_rail_roles import named_rail_role_clue
from .netlist_contract_models import NetlistContract
from .resistor_paths import positive_power_nets


def mapped_shield_return_shared_net_candidates(
    observed: NetlistContract, coverage: ConnectorCoverageReport | None
) -> tuple[MappedShieldReturnCandidate, ...]:
    """Prompt for bonding review without assuming the shield must be isolated."""
    if coverage is None or coverage.status != "COMPLETE" or not coverage.interface_catalog_sha256:
        return ()
    dnp = {ref.casefold() for ref in observed.dnp_components}
    groups: dict[str, dict[str, list[ConnectorMappedPinEvidence]]] = defaultdict(
        lambda: {"shield": [], "return": []}
    )
    for _, contact in sorted(source_matched_connector_pin_evidence(observed, coverage).items()):
        if (
            contact.role not in {"shield", "return"}
            or contact.unconnected_reason is not None
            or len(contact.nets) != 1
            or contact.component_pin.rpartition(".")[0].casefold() in dnp
        ):
            continue
        groups[contact.nets[0]][contact.role].append(contact)
    positive = positive_power_nets(observed)
    return tuple(
        MappedShieldReturnCandidate.from_source(
            MappedShieldReturnEvidence(
                observed, coverage, net, tuple(roles["shield"]), tuple(roles["return"])
            )
        )
        for net, roles in sorted(groups.items())
        if roles["shield"]
        and roles["return"]
        and named_rail_role_clue(net) is None
        and net not in positive
    )
