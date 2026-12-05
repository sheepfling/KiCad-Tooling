"""Review fitted ICs when no operating-range map has been authored."""

from __future__ import annotations

from .design_lint_power_supply_range_coverage_models import SupplyRangeCoverageConfiguration
from .design_lint_rule_types import DesignLintRuleId
from .design_lint_types import Candidate
from .netlist_contract_models import NetlistContract
from .power_connectivity_ic_inventory import fitted_integrated_circuit_pin_inventories

RULE_ID: DesignLintRuleId = "power.component_supply_range_map_unconfigured"


def supply_range_map_configuration_candidates(
    observed: NetlistContract,
    configuration: SupplyRangeCoverageConfiguration | None,
) -> tuple[Candidate, ...]:
    """Prompt for range-map applicability when fitted IC power inputs are present."""
    if configuration is None or configuration.status != "missing":
        return ()

    candidates: list[Candidate] = []
    for inventory in fitted_integrated_circuit_pin_inventories(observed):
        power_inputs = tuple(
            pin for pin, electrical_type in inventory.typed_pins if electrical_type == "power_in"
        )
        if not power_inputs and not inventory.issues:
            continue
        if power_inputs:
            subject = f"{inventory.reference}: IC supply-range coverage is not configured"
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
            "supply_range_map_status": (configuration.status,),
            "design_lint_policy_path": (configuration.policy_path,),
            "design_lint_policy_sha256": (configuration.policy_sha256,),
            "native_netlist_sha256": (configuration.native_netlist_sha256,),
        }
        message = (
            f"{detail}. The current design-lint policy has no component supply voltage-range map. "
            "Review whether this fitted IC needs source-backed operating-range coverage. If it "
            "applies, add an exact per-pin range with its reviewed basis; otherwise disable this "
            "prompt with a reason or ignore this exact finding. This REVIEW does not infer an "
            "expected voltage, rail, device function, shared ground, or PCB continuity."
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
