"""Named power peers respect explicitly reviewed connector opens."""

import pytest

from kicad_tooling.hwrepo.connector_coverage_models import ConnectorInterfaceReview
from kicad_tooling.hwrepo.connector_power_peer_dispositions import validate_power_peer_dispositions

pytestmark = [pytest.mark.design_lint, pytest.mark.connector_lint, pytest.mark.power_lint]


def reviews(
    *, open_first: bool, open_second: bool, all_pins: bool
) -> tuple[ConnectorInterfaceReview, ...]:
    source = ConnectorInterfaceReview(
        reference="J1",
        disposition="interface",
        basis="Synthetic power policy",
        interface_id="power",
        pin_map={"1": "1"},
        require_external_power_peer=True,
        required_power_peer_pins={"1": ("J2.1", "U1.1")},
        require_all_power_peer_pins=all_pins,
    )
    peer = ConnectorInterfaceReview(
        reference="J2",
        disposition="interface",
        basis="Synthetic peer review",
        interface_id="power",
        pin_map={"1": "1"},
        unconnected_pin_reasons={"1": "Unused"} if open_first else {},
    )
    other = ConnectorInterfaceReview(
        reference="U1",
        disposition="interface",
        basis="Synthetic open review",
        interface_id="power",
        pin_map={"1": "1"},
        unconnected_pin_reasons={"1": "Unused"} if open_second else {},
    )
    return source, peer, other


@pytest.mark.parametrize(
    ("first", "second", "all_pins", "conflict"),
    (
        (False, False, False, False),
        (True, False, False, False),
        (False, True, False, False),
        (True, True, False, True),
        (True, False, True, True),
        (False, True, True, True),
        (False, False, True, False),
    ),
)
def test_named_power_peer_open_policy(
    first: bool, second: bool, all_pins: bool, conflict: bool
) -> None:
    inputs = reviews(open_first=first, open_second=second, all_pins=all_pins)
    if conflict:
        with pytest.raises(ValueError, match="reviewed open contacts"):
            validate_power_peer_dispositions(inputs)
    else:
        validate_power_peer_dispositions(inputs)


def test_open_source_cannot_require_named_power_peer() -> None:
    source, peer, other = reviews(open_first=False, open_second=False, all_pins=False)
    source = ConnectorInterfaceReview.model_validate(
        {**source.model_dump(), "unconnected_pin_reasons": {"1": "Unused"}}
    )
    with pytest.raises(ValueError, match="source J1.1 is explicitly open"):
        validate_power_peer_dispositions((source, peer, other))
