"""Comparison scope must be resolved over the complete mapped population."""

import pytest

from kicad_tooling.hwrepo.connector_comparison_scope_types import ConnectorComparisonScope
from kicad_tooling.hwrepo.connector_mapped_role_contacts import (
    contacts_share_comparison_scope,
    source_matched_role_contacts,
)
from tests.design_lint_fixtures.mapped_cross_return import (
    cross_return_coverage,
    cross_return_source,
)

pytestmark = [
    pytest.mark.design_lint,
    pytest.mark.connector_lint,
    pytest.mark.power_lint,
    pytest.mark.design_lint_rule(rule_id="connector.mapped_cross_return_domain_split"),
    pytest.mark.design_lint_rule(rule_id="connector.mapped_cross_supply_domain_split"),
]


def test_selected_contacts_cannot_hide_an_unscoped_population_member() -> None:
    source = cross_return_source()
    contacts = source_matched_role_contacts(source, cross_return_coverage(source), "return")
    third = contacts[0].model_copy(update={"component_pin": "J3.1"})
    scopes = {
        "J1": ConnectorComparisonScope("one", "Synthetic"),
        "J2": ConnectorComparisonScope("two", "Synthetic"),
    }
    assert not contacts_share_comparison_scope(contacts, contacts, scopes)
    assert contacts_share_comparison_scope(contacts, (*contacts, third), scopes)
