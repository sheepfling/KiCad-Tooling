"""Find generic connector contacts on explicitly identified I3C line pairs."""

from __future__ import annotations

from .bus_signal_roles import i3c_signal_identity
from .connector_coverage_models import ConnectorCoverageReport
from .i3c_generic_connector_models import I3cGenericConnectorPair, I3cGenericEndpointPair
from .netlist_contract_models import NetlistContract
from .two_wire_generic_connector_candidates import generic_two_wire_connector_pairs
from .two_wire_generic_connector_models import TwoWireSignalIdentity


def generic_i3c_connector_pairs(
    observed: NetlistContract,
    reviewed_connector_references: tuple[str, ...] = (),
    connector_coverage: ConnectorCoverageReport | None = None,
) -> tuple[I3cGenericConnectorPair, ...]:
    """Identify generic contacts on exact native I3C SDA/SCL nets."""
    pairs = generic_two_wire_connector_pairs(
        observed,
        signal_identity=_i3c_signal_identity,
        connector_role_matches=_i3c_connector_role_matches,
        reviewed_connector_references=reviewed_connector_references,
        connector_coverage=connector_coverage,
    )
    return tuple(
        I3cGenericConnectorPair(
            connector_reference=pair.connector_reference,
            connector_pin_count=pair.connector_pin_count,
            sda_connector_pins=pair.sda_connector_pins,
            sda_connector_functions=pair.sda_connector_functions,
            sda_net=pair.sda_net,
            scl_connector_pins=pair.scl_connector_pins,
            scl_connector_functions=pair.scl_connector_functions,
            scl_net=pair.scl_net,
            endpoint_pairs=tuple(
                I3cGenericEndpointPair(
                    reference=endpoint.reference,
                    channel=endpoint.channel,
                    sda_pin=endpoint.sda_pin,
                    sda_net=endpoint.sda_net,
                    scl_pin=endpoint.scl_pin,
                    scl_net=endpoint.scl_net,
                )
                for endpoint in pair.endpoint_pairs
            ),
        )
        for pair in pairs
    )


def _i3c_signal_identity(function: str) -> TwoWireSignalIdentity | None:
    identity = i3c_signal_identity(function)
    if identity is None:
        return None
    return TwoWireSignalIdentity(channel=identity.channel, role=identity.role)


def _i3c_connector_role_matches(
    interface_signal: str,
    expected_role: str,
    expected_channel: str | None,
) -> bool:
    identity = i3c_signal_identity(interface_signal)
    return (
        identity is not None
        and identity.role == expected_role
        and identity.channel == expected_channel
    )
