"""Compare reviewed pull-up supply bounds with downstream input requirements."""

from decimal import Decimal

from .power_sequence_models import PowerSequenceMap


def power_sequence_voltage_issues(sequence: PowerSequenceMap) -> dict[str, tuple[str, ...]]:
    """Check static high-state bounds for explicitly mapped dependencies only."""
    stages = {stage.id.casefold(): stage for stage in sequence.stages}
    issues: dict[str, list[str]] = {}
    for dependency in sorted(sequence.dependencies, key=lambda item: item.id.casefold()):
        receiver = dependency.receiver_voltage
        if receiver is None:
            continue
        predecessor = stages[dependency.predecessor_stage.casefold()]
        pullup = predecessor.power_good_pullup
        if pullup is None or pullup.supply_voltage is None:
            continue  # Contract validation requires these bounds.
        supply = pullup.supply_voltage
        problems: list[str] = []
        minimum_high = Decimal(str(supply.minimum_v)) - Decimal(str(supply.maximum_drop_v))
        if minimum_high < Decimal(str(receiver.high_required_v)):
            problems.append(
                f"minimum static input high {minimum_high:g} V is below required input high "
                f"{receiver.high_required_v:g} V"
            )
        if Decimal(str(supply.maximum_v)) > Decimal(str(receiver.absolute_maximum_v)):
            problems.append(
                f"maximum pull-up supply {supply.maximum_v:g} V exceeds absolute input maximum "
                f"{receiver.absolute_maximum_v:g} V"
            )
        if problems:
            issues.setdefault(dependency.successor_stage.casefold(), []).append(
                f"{dependency.id}: {'; '.join(problems)}; supply source={supply.source} "
                f"({supply.conditions}); receiver source={receiver.source} ({receiver.conditions})"
            )
    return {stage: tuple(values) for stage, values in issues.items()}
