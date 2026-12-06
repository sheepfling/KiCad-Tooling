"""Review fitted IC power outputs when source disposition is not enabled."""

from __future__ import annotations

from .design_lint_power_connectivity_coverage_models import (
    PowerConnectivityCoverageConfiguration,
)
from .design_lint_rule_types import DesignLintRuleId
from .design_lint_types import Candidate
from .netlist_contract_models import NetlistContract
from .power_connectivity_ic_inventory import fitted_integrated_circuit_pin_inventories

RULE_ID: DesignLintRuleId = "power.ic_power_output_coverage_unconfigured"


def fitted_ic_power_output_coverage_configuration_candidates(
    observed: NetlistContract,
    configuration: PowerConnectivityCoverageConfiguration | None,
) -> tuple[Candidate, ...]:
    """Prompt for source or non-source dispositions without guessing output intent."""
    if (
        configuration is None
        or configuration.status == "not_applicable"
        or configuration.component_power_output_coverage == "required"
    ):
        return ()

    candidates: list[Candidate] = []
    for inventory in fitted_integrated_circuit_pin_inventories(observed):
        output_pins = tuple(
            pin for pin, electrical_type in inventory.typed_pins if electrical_type == "power_out"
        )
        if not output_pins and not inventory.issues:
            continue
        if output_pins:
            subject = f"{inventory.reference}: IC power-output coverage is not configured"
            detail = "native power_out pins: " + ", ".join(output_pins)
        else:
            subject = f"{inventory.reference}: IC power-output inventory is incomplete"
            detail = "native power-output pins cannot be fully identified"
        if inventory.issues:
            detail += "; pin inventory issues: " + "; ".join(inventory.issues)

        evidence = {
            "reference": (inventory.reference,),
            "native_power_output_pins": output_pins or ("unavailable",),
            "native_pin_inventory_issues": inventory.issues or ("none",),
            "coverage_configuration_status": (configuration.status,),
            "input_coverage_mode": (configuration.input_coverage_mode or "none",),
            "component_power_output_coverage": (configuration.component_power_output_coverage,),
            "electrical_requirements_path": (
                configuration.electrical_requirements_path or "not-configured",
            ),
            "electrical_requirements_sha256": (
                configuration.electrical_requirements_sha256 or "not-available",
            ),
            "native_netlist_sha256": (configuration.native_netlist_sha256 or "not-available",),
        }
        message = (
            f"{detail}. The electrical contract does not require fitted IC power-output coverage. "
            "Review each pin as a source endpoint or an explicitly non-source output, then enable "
            "component_power_output_coverage if every fitted output needs an authored disposition. "
            "This REVIEW does not infer that a pin is a board rail or that it must be connected."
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
