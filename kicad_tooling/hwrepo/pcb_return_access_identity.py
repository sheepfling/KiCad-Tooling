"""Reconcile PCB return identities with test-access endpoints and targets."""

from .pcb_return_path_models import PcbReturnPathsAnalysis
from .pcb_test_access_models import TestAccessAnalysis
from .test_access_identity import validate_access_external_identities


def validate_return_access_identities(
    returns: PcbReturnPathsAnalysis, access: TestAccessAnalysis
) -> None:
    """Require shared access components to match the reviewed return identity."""
    identities: dict[str, tuple[str | None, str | None]] = {}
    for domain in returns.domains:
        for endpoint in domain.endpoints:
            identity = endpoint.schematic_identity
            identities[endpoint.pad.split(".", 1)[0].casefold()] = (
                identity.symbol if identity is not None else None,
                endpoint.footprint,
            )
        for bond in domain.bonds:
            identity = bond.schematic_identity
            identities[bond.reference.casefold()] = (
                identity.symbol if identity is not None else None,
                bond.footprint,
            )
    validate_access_external_identities(access.decisions, identities, owner="PCB return")
