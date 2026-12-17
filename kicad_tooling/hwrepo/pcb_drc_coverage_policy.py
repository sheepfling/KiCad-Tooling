"""Validate retained DRC constraint evidence against the authored severity policy."""

from collections.abc import Iterable

from .pcb_drc_models import PcbDrcConstraintCoverage


def drc_severity_policy_matches(
    constraints: Iterable[PcbDrcConstraintCoverage], *, require_explicit_error: bool
) -> bool:
    """Reject credited coverage that lacks the explicitly required error severity."""
    return not require_explicit_error or all(
        item.status != "COVERED" or item.observed_severity == "error" for item in constraints
    )
