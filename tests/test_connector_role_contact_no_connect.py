"""No-connect native types cannot establish mapped role topology."""

import pytest

from kicad_tooling.hwrepo.connector_board_side_contacts import connector_board_side_candidates
from kicad_tooling.hwrepo.connector_board_side_signal import connector_signal_board_side_candidates
from kicad_tooling.hwrepo.connector_mapped_role_contacts import source_matched_role_contacts
from tests.design_lint_fixtures.connector_return_distribution import (
    connector_coverage,
    observed_link,
)

pytestmark = [pytest.mark.design_lint, pytest.mark.connector_lint]


@pytest.mark.parametrize("electrical_type", ("passive", "no_connect", "NO_CONNECT"))
def test_no_connect_cannot_establish_role_topology(electrical_type: str) -> None:
    roles = ("signal", "supply", "return")
    observed = observed_link(roles).model_copy(
        update={"pin_electrical_types": {f"J1.{n}": electrical_type for n in range(1, 4)}}
    )
    coverage = connector_coverage(roles, observed=observed)
    connected = electrical_type == "passive"
    assert bool(source_matched_role_contacts(observed, coverage, "return")) == connected
    assert bool(connector_board_side_candidates(observed, coverage)) == connected
    assert bool(connector_signal_board_side_candidates(observed, coverage)) == connected
