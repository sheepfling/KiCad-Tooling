"""Required connector power checks must use fitted connector evidence."""

import pytest

from kicad_tooling.hwrepo.connector_coverage import evaluate
from kicad_tooling.hwrepo.models import ConnectorInterfaceReview
from tests.design_lint_fixtures.connector_coverage import uart_header_interface, uart_peer_netlist

pytestmark = [pytest.mark.design_lint, pytest.mark.connector_lint, pytest.mark.power_lint]


@pytest.mark.parametrize("fitted", (False, True))
@pytest.mark.parametrize("required", (False, True))
def test_connector_power_policy_respects_population(fitted: bool, required: bool) -> None:
    observed = uart_peer_netlist().model_copy(update={"dnp_components": () if fitted else ("J1",)})
    review = ConnectorInterfaceReview(
        reference="J1",
        disposition="interface",
        basis="Synthetic population review",
        interface_id="uart",
        pin_map={"1": "1", "2": "2", "3": "3"},
        require_connected_power_roles=required,
    )
    report = evaluate(observed, ("uart",), (review,), {"uart": uart_header_interface("uart")})
    entry = next(item for item in report.entries if item.reference == "J1")
    assert (entry.status == "COVERED") == (fitted or not required)
    if required and not fitted:
        assert any("fitted connector" in issue for issue in entry.issues)
