"""Collect mapped connector contact findings in stable report order."""

from __future__ import annotations

from .connector_coverage_models import ConnectorCoverageReport
from .connector_mapped_cross_return_domains import mapped_cross_return_domain_candidates
from .connector_mapped_cross_supply_domains import mapped_cross_supply_domain_candidates
from .connector_mapped_interface_pins import (
    mapped_other_contacts_on_named_rails,
    mapped_shield_contacts_on_return_nets,
    mapped_shield_contacts_on_supply_rails,
    mapped_signal_contacts_on_named_rails,
    mapped_supply_contacts_on_return_nets,
    unassigned_mapped_interface_other_pins,
    unassigned_mapped_interface_power_contacts,
    unassigned_mapped_interface_shield_pins,
    unassigned_mapped_interface_signal_pins,
)
from .connector_mapped_power_return_sharing import mapped_power_contact_sharing_candidates
from .connector_mapped_return_split_nets import mapped_return_contacts_split_nets
from .connector_mapped_shield_signal_sharing import (
    mapped_shields_sharing_signal_nets,
    mapped_signals_sharing_return_nets,
    mapped_signals_sharing_supply_nets,
)
from .connector_mapped_signal_sharing import mapped_distinct_signal_contacts_sharing_net
from .connector_mapped_signal_split_nets import mapped_repeated_signal_contacts_split_nets
from .connector_mapped_supply_split_nets import mapped_supply_contacts_split_nets
from .design_lint_mapped_function_voltage import mapped_function_voltage_candidates
from .design_lint_mapped_return_function_voltage import mapped_return_function_voltage_candidates
from .design_lint_mapped_return_voltage import mapped_return_voltage_candidates
from .design_lint_mapped_voltage_labels import mapped_voltage_label_candidates
from .design_lint_types import Candidate
from .netlist_contract_models import NetlistContract


def mapped_connector_candidates(
    observed: NetlistContract,
    connector_coverage: ConnectorCoverageReport | None,
    repeated_pin_evidence: set[str],
) -> tuple[Candidate, ...]:
    """Collect findings for source-matched project connector mappings."""
    found: list[Candidate] = []
    found.extend(unassigned_mapped_interface_signal_pins(observed, connector_coverage))
    found.extend(unassigned_mapped_interface_shield_pins(observed, connector_coverage))
    found.extend(unassigned_mapped_interface_other_pins(observed, connector_coverage))
    found.extend(mapped_other_contacts_on_named_rails(observed, connector_coverage))
    found.extend(mapped_supply_contacts_on_return_nets(observed, connector_coverage))
    found.extend(mapped_signal_contacts_on_named_rails(observed, connector_coverage))
    found.extend(mapped_distinct_signal_contacts_sharing_net(observed, connector_coverage))
    found.extend(mapped_repeated_signal_contacts_split_nets(observed, connector_coverage))
    found.extend(mapped_power_contact_sharing_candidates(observed, connector_coverage))
    found.extend(mapped_supply_contacts_split_nets(observed, connector_coverage))
    found.extend(mapped_voltage_label_candidates(observed, connector_coverage))
    found.extend(mapped_return_voltage_candidates(observed, connector_coverage))
    found.extend(mapped_return_function_voltage_candidates(observed, connector_coverage))
    found.extend(mapped_function_voltage_candidates(observed, connector_coverage))
    found.extend(mapped_return_contacts_split_nets(observed, connector_coverage))
    found.extend(mapped_cross_return_domain_candidates(observed, connector_coverage))
    found.extend(mapped_cross_supply_domain_candidates(observed, connector_coverage))
    found.extend(mapped_shield_contacts_on_return_nets(observed, connector_coverage))
    found.extend(mapped_shield_contacts_on_supply_rails(observed, connector_coverage))
    found.extend(mapped_shields_sharing_signal_nets(observed, connector_coverage))
    found.extend(mapped_signals_sharing_return_nets(observed, connector_coverage))
    found.extend(mapped_signals_sharing_supply_nets(observed, connector_coverage))
    found.extend(
        unassigned_mapped_interface_power_contacts(
            observed,
            connector_coverage,
            excluded_pins=frozenset(pin.casefold() for pin in repeated_pin_evidence),
        )
    )

    return tuple(found)
