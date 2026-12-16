"""Exercise aggregate current limits against a native synthetic connector."""

from .hwrepo.connector_contact_rating_models import (
    ConnectorContactCurrentRequirement,
    ConnectorContactGroupCurrentLimit,
    ConnectorContactRatingAnalysis,
    ConnectorContactRatingRequirement,
)
from .hwrepo.connector_contact_ratings import connector_contact_rating_checks
from .hwrepo.netlist_contract_models import NetlistContract


def connector_group_fixture_status(observed: NetlistContract, second_current: float) -> str:
    """Check a reviewed synthetic sum with both individual contacts within limits."""
    contacts = tuple(
        ConnectorContactCurrentRequirement(
            id=f"contact-{number}",
            pin_number=number,
            expected_function=f"Pin_{number}",
            expected_net=net,
            rated_current_a=3,
            derated_allowable_current_a=2,
            maximum_expected_current_a=current,
            maximum_utilization_fraction=0.8,
            rating_source="Synthetic contact specification",
            rating_conditions="Synthetic two-contact ambient conditions",
            derating_basis="Synthetic reviewed allowance",
            load_basis="Synthetic maximum contact allocation",
        )
        for number, net, current in (("1", "CONTACT_CURRENT", 0.8), ("2", "GND", second_current))
    )
    requirement = ConnectorContactRatingRequirement(
        id="host-connector",
        reference="J1",
        expected_symbol="Connector_Generic:Conn_01x02",
        expected_footprint="Synthetic:Header_1x02",
        expected_part_id="SYNTHETIC-HEADER-2P-3A",
        native_pin_numbers=("1", "2"),
        contacts=contacts,
        current_groups=(
            ConnectorContactGroupCurrentLimit(
                id="bank",
                contact_ids=("contact-1", "contact-2"),
                rated_total_current_a=3,
                allowable_total_current_a=2,
                maximum_utilization_fraction=0.8,
                rating_source="Synthetic bank specification",
                rating_conditions="Synthetic two loaded contacts",
                derating_basis="Synthetic reviewed bank allowance",
                load_basis="Sum of maximum contact allocations",
            ),
        ),
    )
    spec = ConnectorContactRatingAnalysis(
        basis="Synthetic group review", requirements=(requirement,)
    )
    checks = connector_contact_rating_checks(spec, observed)
    if any(check.status != "PASS" for check in checks[:-1]):
        raise ValueError("Native connector group identity or contact checks failed")
    return checks[-1].status
