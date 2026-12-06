"""Review fitted IC power-input pins when endpoint coverage is not enabled."""

from __future__ import annotations

from .design_lint_power_connectivity_coverage_models import PowerConnectivityCoverageConfiguration
from .design_lint_rule_types import DesignLintRuleId
from .design_lint_types import Candidate
from .netlist_contract_models import NetlistContract
from .power_connectivity_ic_inventory import fitted_integrated_circuit_pin_inventories

RULE_ID: DesignLintRuleId = "power.ic_power_input_coverage_unconfigured"


def fitted_ic_power_input_coverage_configuration_candidates(
    observed: NetlistContract,
    configuration: PowerConnectivityCoverageConfiguration | None,
) -> tuple[Candidate, ...]:
    """Prompt for an authored coverage decision without asserting rail intent."""
    if configuration is None or configuration.status in {"required", "not_applicable"}:
        return ()

    candidates: list[Candidate] = []
    for inventory in fitted_integrated_circuit_pin_inventories(observed):
        power_inputs = tuple(
            pin for pin, electrical_type in inventory.typed_pins if electrical_type == "power_in"
        )
        if not power_inputs and not inventory.issues:
            continue
        if power_inputs:
            subject = f"{inventory.reference}: IC power-input coverage is not configured"
            detail = "native power_in pins: " + ", ".join(power_inputs)
        else:
            subject = f"{inventory.reference}: IC power-input inventory is incomplete"
            detail = "native power-input pins cannot be fully identified"
        if inventory.issues:
            detail += "; pin inventory issues: " + "; ".join(inventory.issues)

        evidence = {
            "reference": (inventory.reference,),
            "native_power_input_pins": power_inputs or ("unavailable",),
            "native_pin_inventory_issues": inventory.issues or ("none",),
            "coverage_configuration_status": (configuration.status,),
            "coverage_mode": (configuration.input_coverage_mode or "none",),
            "electrical_requirements_path": (
                configuration.electrical_requirements_path or "not-configured",
            ),
            "electrical_requirements_sha256": (
                configuration.electrical_requirements_sha256 or "not-available",
            ),
            "native_netlist_sha256": (configuration.native_netlist_sha256 or "not-available",),
        }
        message = (
            f"{detail}. The electrical contract does not require fitted IC power-input coverage. "
            "Review the native pin metadata, then enable component_power_input_coverage or "
            "component_supply_pin_coverage if every input needs an authored source/load endpoint "
            "or explicit open-pin reason. This REVIEW does not infer a required rail, shared "
            "ground, device function, or PCB continuity."
        )
        if configuration.status == "pending" and configuration.reason:
            message += (
                f" The authored power-connectivity decision is pending: {configuration.reason}."
            )
        candidates.append(
            Candidate(
                rule_id=RULE_ID,
                subject=subject,
                message=message,
                evidence=evidence,
            )
        )
    return tuple(candidates)
