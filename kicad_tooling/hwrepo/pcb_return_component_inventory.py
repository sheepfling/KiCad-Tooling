"""Collect validated component metadata from PCB return requirements."""

from .pcb_return_path_models import PcbReturnPathsAnalysis


def return_component_identities(
    returns: PcbReturnPathsAnalysis,
) -> dict[str, tuple[str | None, str]]:
    """Preserve a declared symbol across endpoints with unspecified identity."""
    identities: dict[str, tuple[str | None, str]] = {}
    for domain in returns.domains:
        for reference, footprint, identity in (
            *(
                (item.pad.split(".", 1)[0], item.footprint, item.schematic_identity)
                for item in domain.endpoints
            ),
            *((item.reference, item.footprint, item.schematic_identity) for item in domain.bonds),
        ):
            key = reference.casefold()
            previous_symbol = identities.get(key, (None, footprint))[0]
            symbol = identity.symbol if identity is not None else previous_symbol
            identities[key] = (symbol, footprint)
    return identities
