"""Native fault/control acceptance for unreviewed assigned connector power inputs."""

from __future__ import annotations

from .ci_hosted_connector_return_context import ConnectorReturnFixtureContext
from .hwrepo.connector_coverage import evaluate as evaluate_connector_coverage
from .hwrepo.design_lint_connectors_unreviewed_power_input import (
    unreviewed_connected_power_input_candidates,
)
from .hwrepo.models import ConnectorInterfaceReview, ConnectorInventoryReview


def verify_unreviewed_connected_power_input(ctx: ConnectorReturnFixtureContext) -> None:
    """Check that native assigned power inputs need a pinout disposition, then suppress it."""
    observed = ctx.observed_contracts["unconnected-generic-power-input-control", "first"]
    native_hash = ctx.netlist_hashes["unconnected-generic-power-input-control", "first"]
    inventory = ConnectorInventoryReview(
        basis="Synthetic native control reviewed the complete connector inventory"
    )
    unreviewed = evaluate_connector_coverage(observed, (), (), inventory_review=inventory)
    candidates = unreviewed_connected_power_input_candidates(observed, unreviewed, native_hash)
    if tuple(item.subject for item in candidates) != (
        "J1.1: assigned native power-input contact is not in connector review",
        "J2.1: assigned native power-input contact is not in connector review",
    ):
        raise ValueError("Native assigned power-input contacts lost their pinout review prompts")
    if any(item.evidence["native_netlist_sha256"] != (native_hash,) for item in candidates):
        raise ValueError("Native connector review candidates lost their exact netlist binding")

    reviewed = evaluate_connector_coverage(
        observed,
        (),
        tuple(
            ConnectorInterfaceReview(
                reference=reference,
                disposition="not_applicable",
                basis="Synthetic valid control accounts for this local fixture connector",
            )
            for reference in ("J1", "J2")
        ),
        inventory_review=inventory,
    )
    if unreviewed_connected_power_input_candidates(observed, reviewed, native_hash):
        raise ValueError("Explicit connector dispositions did not suppress the native prompt")

    ctx.log.event(
        f"{ctx.stage_prefix}/assigned-power-input-pinout-review",
        "PASS",
        project=ctx.project,
        kicad_version=ctx.config.kicad_version,
        image=ctx.pinned,
        native_netlist_sha256=native_hash,
        reviewed_contact_subjects=";".join(item.subject for item in candidates),
        valid_control="explicit-not-applicable-connector-dispositions",
    )
