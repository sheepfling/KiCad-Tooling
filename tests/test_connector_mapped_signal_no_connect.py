"""Native no-connect types cannot establish mapped signal relationships."""

import pytest

from kicad_tooling.hwrepo.design_lint_connector_mapped_signal_candidate_evidence import (
    source_matched_generic_connector_signal_contacts,
)
from tests.design_lint_fixtures.connector_return_distribution import (
    connector_coverage,
    observed_link,
)

pytestmark = [pytest.mark.design_lint, pytest.mark.connector_lint, pytest.mark.interface_lint]


@pytest.mark.parametrize("electrical_type", ("passive", "no_connect", "NO_CONNECT"))
def test_no_connect_cannot_establish_signal_relationships(electrical_type: str) -> None:
    roles = ("signal", "signal")
    observed = observed_link(roles).model_copy(
        update={
            "pin_functions": {"J1.1": "Pin_1", "J1.2": "Pin_2"},
            "pin_electrical_types": {"J1.1": electrical_type, "J1.2": "passive"},
        }
    )
    coverage = connector_coverage(roles, observed=observed)
    pins = {
        item.component_pin
        for item in source_matched_generic_connector_signal_contacts(observed, coverage)
    }
    assert pins == ({"J1.1", "J1.2"} if electrical_type == "passive" else {"J1.2"})
