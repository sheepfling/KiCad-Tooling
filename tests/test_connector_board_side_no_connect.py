"""No-connect pins cannot establish board-side power or signal endpoints."""

import pytest

from kicad_tooling.hwrepo.connector_board_side_contacts import connector_board_side_candidates
from kicad_tooling.hwrepo.connector_board_side_signal import connector_signal_board_side_candidates
from kicad_tooling.hwrepo.models import ComponentContract
from tests.design_lint_fixtures.connector_return_distribution import (
    connector_coverage,
    observed_link,
)

pytestmark = [
    pytest.mark.design_lint,
    pytest.mark.connector_lint,
    pytest.mark.design_lint_rule(rule_id="connector.board_side_endpoint_missing"),
    pytest.mark.design_lint_rule(rule_id="connector.signal_board_side_endpoint_missing"),
]


@pytest.mark.parametrize("electrical_type", ("passive", "no_connect"))
def test_no_connect_peer_does_not_establish_board_endpoint(electrical_type: str) -> None:
    roles = ("signal", "supply", "return")
    base = observed_link(roles)
    observed = base.model_copy(
        update={
            "components": {"U1": ComponentContract(value="Synthetic", footprint="Synthetic:IC")},
            "component_symbols": {**base.component_symbols, "U1": "Synthetic:Load"},
            "component_pin_numbers": {**base.component_pin_numbers, "U1": ("1", "2")},
            "nets": {**base.nets, "NET_02": ("J1.2", "U1.1")},
        }
    )
    coverage = connector_coverage(roles, observed=observed)
    observed = observed.model_copy(
        update={
            "pin_electrical_types": {"U1.1": electrical_type, "U1.2": electrical_type},
            "component_pin_numbers": {**observed.component_pin_numbers, "U1": ("1", "2")},
            "nets": {**observed.nets, "NET_01": ("J1.1", "U1.2")},
        }
    )
    power = connector_board_side_candidates(observed, coverage)
    signal = connector_signal_board_side_candidates(observed, coverage)
    expected = {("J1.3",)}
    if electrical_type == "no_connect":
        expected.add(("J1.2",))
    assert {item.evidence["contact"] for item in power} == expected
    assert bool(signal) == (electrical_type == "no_connect")
