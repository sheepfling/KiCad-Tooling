"""Identity checks for source-bound native DRC rule coverage."""

from .pcb_drc_rule_parser import (
    NativeDrcRuleDeclaration,
    NativeRuleConstraint,
    native_rule_declarations,
)


def coverage_rule_declarations(source: str) -> tuple[NativeDrcRuleDeclaration, ...]:
    """Leave unresolved substitutions to the constraint coverage diagnostic."""
    return () if "${" in source else native_rule_declarations(source)


def ambiguous_rule_identity(
    rule_name: str,
    constraints: tuple[NativeRuleConstraint, ...],
    declarations: tuple[NativeDrcRuleDeclaration, ...],
) -> bool:
    """Detect duplicate names even when their constraints are unsupported."""
    ordinals = {
        item.ordinal for item in constraints if item.rule_name.casefold() == rule_name.casefold()
    }
    ordinals.update(
        item.ordinal for item in declarations if item.name.casefold() == rule_name.casefold()
    )
    return len(ordinals) > 1
