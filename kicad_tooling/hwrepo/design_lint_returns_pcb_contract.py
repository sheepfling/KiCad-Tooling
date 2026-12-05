"""Prompt for an authored PCB return contract for mapped connector returns."""

from __future__ import annotations

from .connector_coverage import source_matched_connector_pin_evidence
from .connector_coverage_models import ConnectorCoverageReport, ConnectorMappedPinEvidence
from .design_lint_return_path_coverage_models import PcbReturnPathCoverageConfiguration
from .design_lint_rule_types import DesignLintRuleId
from .design_lint_types import Candidate
from .netlist_contract_models import NetlistContract

RULE_ID: DesignLintRuleId = "returns.pcb_contract_unconfigured"


def connector_return_path_configuration_candidates(
    observed: NetlistContract,
    configuration: PcbReturnPathCoverageConfiguration | None,
    connector_coverage: ConnectorCoverageReport | None,
) -> tuple[Candidate, ...]:
    """Prompt for a PCB return requirement when current mapped returns exist."""
    if (
        configuration is None
        or configuration.status in {"required", "not_applicable"}
        or connector_coverage is None
    ):
        return ()

    current_pins = source_matched_connector_pin_evidence(observed, connector_coverage)
    dnp_references = {reference.casefold() for reference in observed.dnp_components}
    by_reference: dict[str, list[ConnectorMappedPinEvidence]] = {}
    for pin in current_pins.values():
        reference, separator, _ = pin.component_pin.rpartition(".")
        if (
            pin.role == "return"
            and separator
            and reference.casefold() not in dnp_references
            and len(pin.nets) == 1
        ):
            by_reference.setdefault(reference, []).append(pin)

    candidates: list[Candidate] = []
    for reference, mapped_pins in sorted(by_reference.items()):
        mapped_pins.sort(key=lambda item: item.component_pin)
        pins = tuple(item.component_pin for item in mapped_pins)
        assignments = tuple(f"{item.component_pin}={item.nets[0]}" for item in mapped_pins)
        domains = tuple(
            f"{item.component_pin}={item.voltage_domain or 'unspecified'}" for item in mapped_pins
        )
        evidence = {
            "connector_reference": (reference,),
            "mapped_return_pins": pins,
            "assigned_nets": assignments,
            "authored_domains": domains,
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
            "pcb_return_path_status": (configuration.status,),
            "native_netlist_sha256": (configuration.native_netlist_sha256 or "not-available",),
        }
        message = (
            f"Source-matched connector return contacts have current native net assignments "
            f"({', '.join(assignments)}), but no PCB return-path requirement covers them. "
            "Review whether these contacts should be direct, bonded through specified parts, "
            "or intentionally separate, then author the applicable PCB return contract. "
            "This REVIEW does not infer that separate returns must be common or prove copper "
            "continuity."
        )
        if configuration.status == "pending" and configuration.reason:
            message += f" The PCB return-path decision is pending: {configuration.reason}."
        candidates.append(
            Candidate(
                rule_id=RULE_ID,
                subject=f"{reference}: PCB return-path coverage is not configured",
                message=message,
                evidence=evidence,
            )
        )
    return tuple(candidates)
