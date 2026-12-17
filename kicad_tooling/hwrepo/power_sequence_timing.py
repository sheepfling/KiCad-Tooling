"""Conservative timing comparisons for explicitly reviewed sequence bounds."""

from fractions import Fraction

from .power_sequence_models import PowerSequenceMap


def power_sequence_timing_issues(sequence_map: PowerSequenceMap) -> dict[str, tuple[str, ...]]:
    """Compare earliest downstream enable with latest upstream output validity.

    All stage bounds share the upstream enable assertion as time zero. The
    dependency propagation bound includes the path from PG to downstream EN.
    """
    stages = {stage.id.casefold(): stage for stage in sequence_map.stages}
    issues: dict[str, list[str]] = {}
    for dependency in sequence_map.dependencies:
        timing = dependency.timing
        predecessor = stages[dependency.predecessor_stage.casefold()]
        if timing is None or predecessor.timing is None:
            continue
        earliest = Fraction(str(predecessor.timing.power_good_earliest_ms)) + Fraction(
            str(timing.propagation_minimum_ms)
        )
        required = Fraction(str(predecessor.timing.output_valid_latest_ms)) + Fraction(
            str(timing.required_separation_ms)
        )
        if earliest < required:
            issues.setdefault(dependency.successor_stage.casefold(), []).append(
                f"{dependency.id} earliest enable ({earliest} ms) precedes required "
                f"output-valid separation ({required} ms); stage basis: "
                f"{predecessor.timing.basis}; dependency basis: {timing.basis}"
            )
    return {stage: tuple(messages) for stage, messages in issues.items()}
