"""Compare optional project-reviewed connector identity with native evidence."""

from .netlist_contract_models import NetlistContract


def reviewed_connector_identity_issues(
    observed: NetlistContract,
    reference: str,
    *,
    symbol: str | None,
    footprint: str | None,
    part_id: str | None,
) -> tuple[str, ...]:
    """Check only identity fields explicitly requested by the project."""
    component = observed.components.get(reference)
    actual = (
        observed.component_symbols.get(reference),
        component.footprint if component is not None else None,
        component.part_id if component is not None else None,
    )
    return tuple(
        f"{reference} native {label} is {value or 'unknown'}; expected {expected}"
        for label, expected, value in zip(
            ("symbol", "footprint", "PART_ID"), (symbol, footprint, part_id), actual, strict=True
        )
        if expected is not None and value != expected
    )
