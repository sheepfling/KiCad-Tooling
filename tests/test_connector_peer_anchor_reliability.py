"""Native evidence boundaries for shared connector peer anchors."""

import pytest

from kicad_tooling.hwrepo.connector_footprint_peer_metadata_open import (
    connector_footprint_peer_pin_metadata_open_outliers,
)
from kicad_tooling.hwrepo.connector_footprint_peer_missing_metadata_open import (
    connector_footprint_peer_pin_missing_metadata_open_outliers,
)
from tests.connector_footprint_peer_support import peer_metadata_divergence_netlist
from tests.design_lint_fixtures.connector_peer_missing_metadata_open import (
    missing_metadata_open_peer_netlist,
)

pytestmark = [pytest.mark.design_lint, pytest.mark.connector_lint, pytest.mark.interface_lint]


@pytest.mark.parametrize("conflict", ("multiple_nets", "no_connect", "spelling"))
def test_unreliable_anchor_does_not_support_open_peer_review(conflict: str) -> None:
    sources = (
        (
            peer_metadata_divergence_netlist(target_assignments=("UART_RX_NET", None)),
            connector_footprint_peer_pin_metadata_open_outliers,
            "J1.1",
        ),
        (
            missing_metadata_open_peer_netlist(),
            connector_footprint_peer_pin_missing_metadata_open_outliers,
            "J1.2",
        ),
    )
    for source, scan, pin in sources:
        assert scan(source)
        if conflict == "multiple_nets":
            changed = source.model_copy(update={"nets": {**source.nets, "OTHER": (pin,)}})
        elif conflict == "no_connect":
            changed = source.model_copy(
                update={"pin_electrical_types": {**source.pin_electrical_types, pin: "no_connect"}}
            )
        else:
            nets = dict(source.nets)
            nets["OTHER"] = (pin.lower(),)
            changed = source.model_copy(update={"nets": nets})
        assert not scan(changed)
