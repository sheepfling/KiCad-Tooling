"""Unrelated board endpoint checks for synthetic connector verification."""

from kicad_tooling.hwrepo.design_lint_finding_models import DesignLintIgnore, DesignLintRuleOverride
from kicad_tooling.hwrepo.design_lint_policy_models import DesignLintPolicy


def omitted_board_endpoint_rules() -> tuple[DesignLintRuleOverride, ...]:
    return (
        DesignLintRuleOverride(
            rule_id="connector.signal_board_side_endpoint_missing",
            mode="off",
            reason="Synthetic connector verification isolates its authored return and peer requirements.",
        ),
        DesignLintRuleOverride(
            rule_id="connector.board_side_endpoint_missing",
            mode="off",
            reason="Synthetic connector verification omits board-side circuitry.",
        ),
    )


def connector_lint_policy(*, ignores: tuple[DesignLintIgnore, ...] = ()) -> DesignLintPolicy:
    """Disable unrelated lint evidence while retaining connector lint coverage."""
    return DesignLintPolicy(
        ignores=ignores,
        rules=(
            *omitted_board_endpoint_rules(),
            DesignLintRuleOverride(
                rule_id="pcb.schematic_component_inventory",
                mode="off",
                reason="Synthetic connector-verification tests isolate connector review from native PCB inventory",
            ),
            DesignLintRuleOverride(
                rule_id="pcb.schematic_pcb_dnp_mismatch",
                mode="off",
                reason="Synthetic connector-verification tests have no native PCB snapshot",
            ),
            DesignLintRuleOverride(
                rule_id="pcb.schematic_pcb_value_mismatch",
                mode="off",
                reason="Synthetic connector-verification tests have no native PCB value snapshot",
            ),
            DesignLintRuleOverride(
                rule_id="pcb.schematic_pcb_pad_net_mismatch",
                mode="off",
                reason="Synthetic connector-verification tests have no native PCB snapshot",
            ),
            DesignLintRuleOverride(
                rule_id="schematic.duplicate_value_property_conflict",
                mode="off",
                reason="Synthetic connector-verification tests isolate connector findings",
            ),
            DesignLintRuleOverride(
                rule_id="schematic.duplicate_footprint_property_conflict",
                mode="off",
                reason="Synthetic connector-verification tests isolate connector findings",
            ),
            DesignLintRuleOverride(
                rule_id="schematic.duplicate_datasheet_property_conflict",
                mode="off",
                reason="Synthetic connector-verification tests isolate connector findings",
            ),
            DesignLintRuleOverride(
                rule_id="schematic.duplicate_description_property_conflict",
                mode="off",
                reason="Synthetic connector-verification tests isolate connector findings",
            ),
        ),
    )
