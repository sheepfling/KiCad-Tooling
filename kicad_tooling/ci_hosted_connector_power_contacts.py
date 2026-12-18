"""Verify mapped connector power contacts against native DB9 exports."""

from .ci_hosted_connector_return_context import ConnectorReturnFixtureContext
from .hwrepo.connector_coverage import evaluate
from .hwrepo.connector_coverage_models import ConnectorInterfaceReview, ConnectorInventoryReview
from .hwrepo.interface_catalog_models import InterfacePin, InterfaceRecord


def verify_native_power_contacts(ctx: ConnectorReturnFixtureContext) -> None:
    """Check singleton versus shared return nets in the source-pinned fixtures."""
    interface = InterfaceRecord(
        id="synthetic-db9-power",
        revision="synthetic-1",
        pins=tuple(
            InterfacePin(
                number=str(number),
                signal=f"Contact {number}",
                role="return" if number in {7, 9} else "signal",
                direction="bidirectional",
                voltage_domain="synthetic-domain",
                mating=f"Contact {number}",
                orientation="straight",
                mechanical_clearance="synthetic",
            )
            for number in range(1, 10)
        ),
    )
    reviews = tuple(
        ConnectorInterfaceReview(
            reference=f"J{index}",
            disposition="interface",
            basis="Synthetic DB9 contact roles and external peer requirement",
            interface_id=interface.id,
            pin_map={str(number): str(number) for number in range(1, 10)},
            require_connected_power_roles=True,
            require_external_power_peer=True,
            required_power_peer_pins={"7": (f"J{index % 4 + 1}.7", f"J{index % 4 + 1}.9")},
            require_all_power_peer_pins=True,
        )
        for index in range(1, 5)
    )
    for case, expected in (
        ("four-db9-neutral-fault", "INCOMPLETE"),
        ("four-db9-neutral-control", "COMPLETE"),
    ):
        for run in ("first", "repeat"):
            coverage = evaluate(
                ctx.observed_contracts[case, run],
                (interface.id,),
                reviews,
                {interface.id: interface},
                inventory_review=ConnectorInventoryReview(basis="Synthetic complete inventory"),
            )
            if coverage.status != expected:
                raise ValueError(f"{case}: expected {expected}, got {coverage.status}")
            if expected == "INCOMPLETE" and not all(
                any("external component peer" in issue for issue in entry.issues)
                for entry in coverage.entries
            ):
                raise ValueError(f"{case}: missing external power peer evidence")
