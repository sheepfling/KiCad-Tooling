"""Compare assigned pin net diversity with reviewed cardinality bounds."""

from collections.abc import Mapping


def pin_net_cardinality_issues(
    assignments: Mapping[str, str], minimum: int | None, maximum: int | None
) -> tuple[str, ...]:
    """Return a diagnostic when distinct assigned nets fall outside the bounds."""
    count = len(set(assignments.values()))
    if (minimum is not None and count < minimum) or (maximum is not None and count > maximum):
        return (f"observed {count} distinct nets; minimum {minimum}, maximum {maximum}",)
    return ()
