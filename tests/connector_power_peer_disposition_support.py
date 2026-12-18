"""Synthetic connector power policies for disposition and relationship tests."""

from kicad_tooling.hwrepo.connector_coverage_models import ConnectorInterfaceReview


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
