"""Evaluate explicitly authored all-of joins over validated serial paths."""

from fractions import Fraction
from typing import TYPE_CHECKING

from .power_sequence_join_models import PowerSequenceJoinDeadline
from .power_sequence_paths import power_sequence_path_bounds, power_sequence_path_earliest

if TYPE_CHECKING:
    from .power_sequence_models import PowerSequenceMap


def power_sequence_join_bounds(
    sequence: "PowerSequenceMap", join: PowerSequenceJoinDeadline
) -> tuple[str, Fraction, Fraction]:
    """Require distinct incoming paths with one time origin and one destination."""
    paths = {path.id.casefold(): path for path in sequence.path_deadlines}
    dependencies = {item.id.casefold(): item for item in sequence.dependencies}
    roots: dict[str, tuple[Fraction, Fraction]] = {}
    destinations: set[str] = set()
    final_edges: set[str] = set()
    offsets = (
        {item.path_id.casefold(): item for item in join.origins.offsets}
        if join.origins is not None
        else {}
    )
    earliest: list[Fraction] = []
    latest: list[Fraction] = []
    destination: str | None = None
    for id_ in join.path_ids:
        path = paths.get(id_.casefold())
        if path is None:
            raise ValueError("Join must name declared timing paths")
        destination, maximum = power_sequence_path_bounds(sequence, path)
        first = dependencies[path.dependency_ids[0].casefold()]
        offset = offsets.get(id_.casefold())
        root_bounds = (
            (Fraction(str(offset.earliest_ms)), Fraction(str(offset.latest_ms)))
            if offset is not None
            else (Fraction(0), Fraction(0))
        )
        if roots.setdefault(first.predecessor_stage.casefold(), root_bounds) != root_bounds:
            raise ValueError("Paths sharing a root must agree on its reviewed offset")
        destinations.add(destination.casefold())
        final_edges.add(path.dependency_ids[-1].casefold())
        earliest.append(
            power_sequence_path_earliest(sequence, path)
            + (Fraction(str(offset.earliest_ms)) if offset is not None else 0)
        )
        latest.append(maximum + (Fraction(str(offset.latest_ms)) if offset is not None else 0))
    if (
        (len(roots) != 1 and join.origins is None)
        or len(destinations) != 1
        or len(final_edges) != len(join.path_ids)
    ):
        raise ValueError(
            "Join paths require a common root or reviewed origins, a common destination and distinct final edges"
        )
    assert destination is not None
    minimum = max(earliest)
    maximum = max(latest)
    if join.propagation is not None:
        minimum += Fraction(str(join.propagation.minimum_ms))
        maximum += Fraction(str(join.propagation.maximum_ms))
    return destination, minimum, maximum


def power_sequence_join_issues(sequence: "PowerSequenceMap") -> dict[str, tuple[str, ...]]:
    """All-of enable waits for the last arriving input."""
    issues: dict[str, list[str]] = {}
    for join in sequence.join_deadlines:
        stage, earliest, latest = power_sequence_join_bounds(sequence, join)
        if latest > Fraction(str(join.latest_enable_ms)):
            issues.setdefault(stage.casefold(), []).append(
                f"{join.id}: latest all-of enable ({latest} ms) exceeds join deadline "
                f"({join.latest_enable_ms:g} ms); basis: {join.basis}"
            )
        if join.earliest_enable_ms is not None and earliest < Fraction(
            str(join.earliest_enable_ms)
        ):
            issues.setdefault(stage.casefold(), []).append(
                f"{join.id}: earliest all-of enable ({earliest} ms) precedes join minimum "
                f"({join.earliest_enable_ms:g} ms); basis: {join.basis}"
            )
        if join.output_settling_min_ms is not None and join.output_valid_earliest_ms is not None:
            valid = earliest + Fraction(str(join.output_settling_min_ms))
            if valid < Fraction(str(join.output_valid_earliest_ms)):
                issues.setdefault(stage.casefold(), []).append(
                    f"{join.id}: earliest all-of output valid ({valid} ms) precedes minimum "
                    f"({join.output_valid_earliest_ms:g} ms); basis: {join.output_valid_basis}"
                )
        if join.output_settling_max_ms is not None and join.output_valid_latest_ms is not None:
            valid = latest + Fraction(str(join.output_settling_max_ms))
            if valid > Fraction(str(join.output_valid_latest_ms)):
                issues.setdefault(stage.casefold(), []).append(
                    f"{join.id}: latest all-of output valid ({valid} ms) exceeds deadline "
                    f"({join.output_valid_latest_ms:g} ms); basis: {join.output_valid_basis}"
                )
    return {stage: tuple(messages) for stage, messages in issues.items()}
