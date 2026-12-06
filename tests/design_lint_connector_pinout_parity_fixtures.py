"""Catalog references for connector pinout and return-domain parity cases."""

from types import MappingProxyType

from tests.design_lint_unreviewed_active_contact_fixture_refs import (
    UNREVIEWED_ACTIVE_CONTACT_FIXTURES,
)
from tests.design_lint_unreviewed_passive_contact_fixture_refs import (
    UNREVIEWED_PASSIVE_CONTACT_FIXTURES,
)
from tests.design_lint_unreviewed_return_pin_fixture_refs import (
    CONNECTOR_UNREVIEWED_RETURN_PARITY_FIXTURES,
)

CONNECTOR_PINOUT_PARITY_FIXTURES = MappingProxyType(
    {
        **CONNECTOR_UNREVIEWED_RETURN_PARITY_FIXTURES,
        **UNREVIEWED_PASSIVE_CONTACT_FIXTURES,
        **UNREVIEWED_ACTIVE_CONTACT_FIXTURES,
    }
)
