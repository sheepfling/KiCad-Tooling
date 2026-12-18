"""Validate and evaluate explicitly ordered power-sequence timing paths."""

from fractions import Fraction
from typing import TYPE_CHECKING

from .power_sequence_path_models import PowerSequencePathDeadline

if TYPE_CHECKING:
    from .power_sequence_models import PowerSequenceMap


def power_sequence_path_bounds(
    sequence_map: "PowerSequenceMap", path: PowerSequencePathDeadline
) -> tuple[str, Fraction]:
    """Sum worst-case stage power-good and propagation delays along a path.

    Each stage's time origin is its own enable. The final stage's output
    validity is outside this final-enable deadline.
    """
    stages = {stage.id.casefold(): stage for stage in sequence_map.stages}
    dependencies = {item.id.casefold(): item for item in sequence_map.dependencies}
    visited: set[str] = set()
    previous: str | None = None
    total = Fraction(0)
    for identifier in path.dependency_ids:
        dependency = dependencies.get(identifier.casefold())
        if dependency is None:
            raise ValueError("Timing path must name declared dependencies")
        predecessor = dependency.predecessor_stage.casefold()
        successor = dependency.successor_stage.casefold()
        if previous is not None and predecessor != previous:
            raise ValueError("Timing path dependencies must form an ordered contiguous path")
        if not visited:
            visited.add(predecessor)
        if successor in visited:
            raise ValueError("Timing path must not repeat a stage")
        visited.add(successor)
        stage_timing = stages[predecessor].timing
        timing = dependency.timing
        if (
            stage_timing is None
            or stage_timing.power_good_latest_ms is None
            or timing is None
            or timing.propagation_maximum_ms is None
        ):
            raise ValueError("Timing path requires latest power-good and propagation bounds")
        total += Fraction(str(stage_timing.power_good_latest_ms)) + Fraction(
            str(timing.propagation_maximum_ms)
        )
        previous = successor
    assert previous is not None
    return stages[previous].id, total


def power_sequence_path_earliest(
    sequence_map: "PowerSequenceMap", path: PowerSequencePathDeadline
) -> Fraction:
    """Sum minimum delays after the ordered path has been validated."""
    stages = {stage.id.casefold(): stage for stage in sequence_map.stages}
    dependencies = {item.id.casefold(): item for item in sequence_map.dependencies}
    earliest = Fraction(0)
    for identifier in path.dependency_ids:
        dependency = dependencies[identifier.casefold()]
        timing = stages[dependency.predecessor_stage.casefold()].timing
        assert timing is not None and dependency.timing is not None
        earliest += Fraction(str(timing.power_good_earliest_ms)) + Fraction(
            str(dependency.timing.propagation_minimum_ms)
        )
    return earliest


def power_sequence_path_issues(sequence_map: "PowerSequenceMap") -> dict[str, tuple[str, ...]]:
    """Report exceeded deadlines at the final stage of each authored path."""
    issues: dict[str, list[str]] = {}
    for path in sequence_map.path_deadlines:
        stage, latest = power_sequence_path_bounds(sequence_map, path)
        if path.earliest_enable_ms is not None or path.earliest_output_valid_ms is not None:
            earliest = power_sequence_path_earliest(sequence_map, path)
            if path.earliest_enable_ms is not None:
                minimum = Fraction(str(path.earliest_enable_ms))
                if earliest < minimum:
                    issues.setdefault(stage.casefold(), []).append(
                        f"{path.id}: earliest final enable ({earliest} ms) precedes minimum "
                        f"({minimum} ms); basis: {path.basis}"
                    )
            if (
                path.final_output_valid_min_after_enable_ms is not None
                and path.earliest_output_valid_ms is not None
            ):
                valid = earliest + Fraction(str(path.final_output_valid_min_after_enable_ms))
                minimum = Fraction(str(path.earliest_output_valid_ms))
                if valid < minimum:
                    issues.setdefault(stage.casefold(), []).append(
                        f"{path.id}: earliest output valid ({valid} ms) precedes minimum "
                        f"({minimum} ms); basis: {path.earliest_output_valid_basis}"
                    )
        deadline = Fraction(str(path.latest_enable_ms))
        if latest > deadline:
            issues.setdefault(stage.casefold(), []).append(
                f"{path.id}: latest final enable ({latest} ms) exceeds path deadline "
                f"({deadline} ms); basis: {path.basis}"
            )
        if (
            path.final_output_valid_max_after_enable_ms is not None
            and path.output_valid_deadline_ms is not None
        ):
            valid = latest + Fraction(str(path.final_output_valid_max_after_enable_ms))
            valid_deadline = Fraction(str(path.output_valid_deadline_ms))
            if valid > valid_deadline:
                issues.setdefault(stage.casefold(), []).append(
                    f"{path.id}: latest final output valid ({valid} ms) exceeds output-valid "
                    f"deadline ({valid_deadline} ms); basis: {path.output_valid_basis}"
                )
    return {stage: tuple(messages) for stage, messages in issues.items()}
