"""Evaluate assigned power-output connector coverage on native fixture exports."""

from __future__ import annotations

from .hwrepo.connector_coverage import evaluate as evaluate_connector_coverage
from .hwrepo.connector_coverage_models import ConnectorInterfaceReview, ConnectorInventoryReview
from .hwrepo.design_lint_connectors_unreviewed_power_output import (
    unreviewed_connected_power_output_candidates,
)
from .hwrepo.design_lint_types import Candidate
from .hwrepo.model_primitives import Digest
from .hwrepo.netlist_contract_models import NetlistContract


def check_unreviewed_power_output_assignments(
    observed: NetlistContract,
    native_netlist_sha256: Digest,
) -> tuple[Candidate, ...]:
    """Check unaccounted assigned power outputs and explicit not-applicable controls."""
    inventory = ConnectorInventoryReview(
        basis="Synthetic native control reviewed the complete connector inventory"
    )
    unreviewed = evaluate_connector_coverage(observed, (), (), inventory_review=inventory)
    candidates = unreviewed_connected_power_output_candidates(
        observed,
        unreviewed,
        native_netlist_sha256,
    )
    reviewed = evaluate_connector_coverage(
        observed,
        (),
        tuple(
            ConnectorInterfaceReview(
                reference=reference,
                disposition="not_applicable",
                basis="Synthetic valid control explicitly accounts for this fixture connector",
            )
            for reference in ("J1", "J2")
        ),
        inventory_review=inventory,
    )
    if unreviewed_connected_power_output_candidates(observed, reviewed, native_netlist_sha256):
        raise ValueError("Explicit connector dispositions did not suppress the native prompt")
    return candidates
