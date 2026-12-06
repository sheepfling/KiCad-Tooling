"""Review mapped connector supplies when power-connectivity coverage is absent."""

from __future__ import annotations

from .connector_coverage import source_matched_connector_pin_evidence
from .connector_coverage_models import ConnectorCoverageReport, ConnectorMappedPinEvidence
from .design_lint_power_connectivity_coverage_models import PowerConnectivityCoverageConfiguration
from .design_lint_rule_types import DesignLintRuleId
from .design_lint_types import Candidate
from .netlist_contract_models import NetlistContract

RULE_ID: DesignLintRuleId = "power.connector_supply_coverage_unconfigured"


def connector_supply_coverage_configuration_candidates(
    observed: NetlistContract,
    configuration: PowerConnectivityCoverageConfiguration | None,
    connector_coverage: ConnectorCoverageReport | None,
) -> tuple[Candidate, ...]:
    """Prompt for an authored power map when reviewed connector supplies exist."""
    if (
        configuration is None
        or configuration.status == "not_applicable"
        or configuration.power_connectivity_configured
        or connector_coverage is None
    ):
        return ()

    supply_pins = source_matched_connector_pin_evidence(observed, connector_coverage)
    dnp_references = {reference.casefold() for reference in observed.dnp_components}
    by_reference: dict[str, list[ConnectorMappedPinEvidence]] = {}
    for pin in supply_pins.values():
        if pin.role == "supply":
            reference, separator, _ = pin.component_pin.rpartition(".")
            if (
                separator
                and reference.casefold() not in dnp_references
                and not (pin.unconnected_reason is not None and not pin.nets)
            ):
                by_reference.setdefault(reference, []).append(pin)

    candidates: list[Candidate] = []
    for reference, mapped_pins in sorted(by_reference.items()):
        mapped_pins.sort(key=lambda item: item.component_pin)
        pins = tuple(item.component_pin for item in mapped_pins)
        assignments = tuple(
            f"{item.component_pin}={','.join(item.nets) if item.nets else 'open'}"
            for item in mapped_pins
        )
        domains = tuple(
            f"{item.component_pin}={item.voltage_domain or 'unspecified'}" for item in mapped_pins
        )
        evidence = {
            "connector_reference": (reference,),
            "mapped_supply_pins": pins,
            "assigned_nets": assignments,
            "voltage_domains": domains,
            "interface_catalog_path": (
                connector_coverage.interface_catalog_path or "not-available",
            ),
            "interface_catalog_sha256": (
                connector_coverage.interface_catalog_sha256 or "not-available",
            ),
            "electrical_requirements_path": (
                configuration.electrical_requirements_path or "not-configured",
            ),
            "electrical_requirements_sha256": (
                configuration.electrical_requirements_sha256 or "not-available",
            ),
            "power_connectivity_status": (configuration.status,),
            "native_netlist_sha256": (configuration.native_netlist_sha256 or "not-available",),
        }
        detail = ", ".join(assignments)
        message = (
            f"Source-matched connector supply contacts are mapped ({detail}), but no current "
            "power-connectivity contract covers them. Review whether each contact needs an "
            "authored source/load endpoint or an explicit open-pin disposition. This REVIEW does "
            "not infer source direction, require supplies to share a net, or establish PCB "
            "continuity or off-board wiring."
        )
        if configuration.status == "pending" and configuration.reason:
            message += f" The power-connectivity decision is pending: {configuration.reason}."
        candidates.append(
            Candidate(
                rule_id=RULE_ID,
                subject=f"{reference}: connector supply coverage is not configured",
                message=message,
                evidence=evidence,
            )
        )
    return tuple(candidates)
