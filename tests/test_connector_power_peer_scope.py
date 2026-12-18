"""Board-side power peers exclude reviewed connector components."""

import pytest

from kicad_tooling.hwrepo.connector_power_peer_scope import validate_power_peer_scope
from tests.connector_power_peer_disposition_support import reviews

pytestmark = [pytest.mark.design_lint, pytest.mark.connector_lint, pytest.mark.power_lint]


@pytest.mark.parametrize(
    ("peers", "all_pins", "conflict"),
    (
        (("J2.1",), False, True),
        (("J2.1", "U2.1"), False, False),
        (("J2.1", "U2.1"), True, True),
        (("U2.1", "U3.1"), True, False),
    ),
)
def test_exact_board_side_peer_scope(
    peers: tuple[str, ...], all_pins: bool, conflict: bool
) -> None:
    source, connector, other = reviews(open_first=False, open_second=False, all_pins=False)
    source = source.model_copy(
        update={"required_power_peer_pins": {"1": peers}, "require_all_power_peer_pins": all_pins}
    )
    if conflict:
        with pytest.raises(ValueError, match="reviewed connector"):
            validate_power_peer_scope((source, connector, other))
    else:
        validate_power_peer_scope((source, connector, other))


@pytest.mark.parametrize("alternatives", (False, True))
def test_component_board_side_peer_scope(alternatives: bool) -> None:
    source, connector, other = reviews(open_first=False, open_second=False, all_pins=False)
    source = source.model_copy(
        update={
            "required_power_peer_pins": {},
            "required_power_peer_components": {"1": ("J2", "U2") if alternatives else ("J2",)},
        }
    )
    if alternatives:
        validate_power_peer_scope((source, connector, other))
    else:
        with pytest.raises(ValueError, match="reviewed connectors"):
            validate_power_peer_scope((source, connector, other))
