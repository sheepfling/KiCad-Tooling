"""Compare reviewed pull-up supply bounds with downstream input requirements."""

from fractions import Fraction

from .power_sequence_clamp import power_good_clamp_issues
from .power_sequence_fall_time import power_good_fall_issues
from .power_sequence_high_voltage import power_good_maximum_high_v, power_good_minimum_high_v
from .power_sequence_models import PowerSequenceMap
from .power_sequence_resistance import power_good_resistance_bounds
from .power_sequence_rise_time import power_good_rise_issues


def power_sequence_voltage_issues(sequence: PowerSequenceMap) -> dict[str, tuple[str, ...]]:
    """Check static logic and sink bounds for explicitly mapped dependencies only."""
    stages = {stage.id.casefold(): stage for stage in sequence.stages}
    issues: dict[str, list[str]] = {}
    for dependency in sorted(sequence.dependencies, key=lambda item: item.id.casefold()):
        rise_stage = stages[dependency.predecessor_stage.casefold()]
        rise_issues = power_good_rise_issues(dependency, rise_stage)
        if rise_issues:
            issues.setdefault(dependency.successor_stage.casefold(), []).extend(rise_issues)
        fall_issues = power_good_fall_issues(dependency, rise_stage)
        if fall_issues:
            issues.setdefault(dependency.successor_stage.casefold(), []).extend(fall_issues)
        off = dependency.power_off_limits
        if off is not None and off.pullup_maximum_v > off.receiver_absolute_maximum_v:
            issues.setdefault(dependency.successor_stage.casefold(), []).append(
                f"{dependency.id}: power-off pull-up {off.pullup_maximum_v:g} V exceeds "
                f"unpowered input absolute maximum {off.receiver_absolute_maximum_v:g} V; "
                f"{off.source} ({off.conditions})"
            )
        receiver = dependency.receiver_voltage
        predecessor = stages[dependency.predecessor_stage.casefold()]
        pullup = predecessor.power_good_pullup
        if pullup is not None and off is not None:
            clamp_issues = power_good_clamp_issues(pullup, off)
            if clamp_issues:
                issues.setdefault(dependency.successor_stage.casefold(), []).extend(clamp_issues)
        if pullup is None or pullup.supply_voltage is None:
            continue  # No reviewed static supply comparison is configured.
        supply = pullup.supply_voltage
        problems: list[str] = []
        if receiver is not None:
            minimum_high = power_good_minimum_high_v(pullup)
            if minimum_high < Fraction(str(receiver.high_required_v)):
                problems.append(
                    f"minimum static input high {minimum_high} V is below required input high "
                    f"{receiver.high_required_v:g} V"
                )
            maximum_high = power_good_maximum_high_v(pullup)
            if maximum_high > Fraction(str(receiver.absolute_maximum_v)):
                problems.append(
                    f"maximum static input high {maximum_high} V exceeds absolute input maximum "
                    f"{receiver.absolute_maximum_v:g} V"
                )
        low = dependency.receiver_low_limits
        sink = pullup.sink_limits
        if sink is not None:
            current_ma = (
                (Fraction(str(supply.maximum_v)) - Fraction(str(sink.low_minimum_v)))
                * 1000
                / power_good_resistance_bounds(pullup)[0]
            )
            if pullup.low_source_load is not None:
                current_ma += Fraction(str(pullup.low_source_load.maximum_source_ma))
            if current_ma > Fraction(str(sink.sink_capacity_ma)):
                problems.append(
                    f"worst-case pull-up current {current_ma} mA exceeds sink capacity "
                    f"{sink.sink_capacity_ma:g} mA"
                )
        if low is not None and sink is not None:
            if sink.low_maximum_v > low.low_maximum_v:
                problems.append(
                    f"output low {sink.low_maximum_v:g} V exceeds receiver low threshold "
                    f"{low.low_maximum_v:g} V"
                )
            if sink.low_minimum_v < low.absolute_minimum_v:
                problems.append(
                    f"output low {sink.low_minimum_v:g} V is below receiver absolute minimum "
                    f"{low.absolute_minimum_v:g} V"
                )
        if problems:
            sources = [f"supply source={supply.source} ({supply.conditions})"]
            if pullup.high_leakage is not None:
                leakage = pullup.high_leakage
                sources.append(f"high leakage source={leakage.source} ({leakage.conditions})")
            if pullup.high_source_load is not None:
                load = pullup.high_source_load
                sources.append(f"high source load={load.source} ({load.conditions})")
            if receiver is not None:
                sources.append(f"receiver source={receiver.source} ({receiver.conditions})")
            if sink is not None:
                sources.append(f"sink source={sink.source} ({sink.conditions})")
            if pullup.low_source_load is not None:
                load = pullup.low_source_load
                sources.append(f"low source load={load.source} ({load.conditions})")
            if low is not None:
                sources.append(f"receiver low source={low.source} ({low.conditions})")
            issues.setdefault(dependency.successor_stage.casefold(), []).append(
                f"{dependency.id}: {'; '.join(problems)}; {'; '.join(sources)}"
            )
    return {stage: tuple(values) for stage, values in issues.items()}
