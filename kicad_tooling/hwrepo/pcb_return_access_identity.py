"""Reconcile PCB return identities with test-access endpoints and targets."""

from .pcb_return_component_inventory import return_component_identities
from .pcb_return_path_models import PcbReturnPathsAnalysis
from .pcb_test_access_models import TestAccessAnalysis
from .test_access_identity import validate_access_external_identities


def validate_return_access_identities(
    returns: PcbReturnPathsAnalysis, access: TestAccessAnalysis
) -> None:
    """Require shared access components to match the reviewed return identity."""
    validate_access_external_identities(
        access.decisions, return_component_identities(returns), owner="PCB return"
    )
