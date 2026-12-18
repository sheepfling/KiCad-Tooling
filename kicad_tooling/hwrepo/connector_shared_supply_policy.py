"""Validate authored shared-supply scope before scanning connectors."""


def validate_shared_supply_policy(
    required: bool, common: bool, group: str | None, expected: tuple[str, ...]
) -> None:
    """Reject incomplete or ambiguous shared-supply policies."""
    if required and not common:
        raise ValueError("Shared supply review requires common supply net review")
    if (group is not None or expected) and not required:
        raise ValueError("Supply group and inventory require shared supply review")
    if len({ref.casefold() for ref in expected}) != len(expected):
        raise ValueError("Expected supply connectors must be unique")
