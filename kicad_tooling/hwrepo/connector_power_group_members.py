"""Validate optional explicit membership of reviewed connector power groups."""

from .connector_coverage_models import ConnectorCoverageEntry


def power_group_membership_issue(members: list[ConnectorCoverageEntry]) -> str | None:
    """Reject inconsistent or incomplete declared group membership."""
    declarations = {
        frozenset(ref.casefold() for ref in member.power_domain_group_members) for member in members
    }
    if len(declarations) != 1:
        return "Power comparison group requires consistent member declarations"
    declared = next(iter(declarations))
    actual = frozenset(member.reference.casefold() for member in members)
    if declared and declared != actual:
        return (
            f"Power comparison group members differ from review. "
            f"Missing: {', '.join(sorted(declared - actual)) or 'none'}; "
            f"unexpected: {', '.join(sorted(actual - declared)) or 'none'}"
        )
    return None
