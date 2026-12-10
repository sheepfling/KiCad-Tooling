"""Typed, source-bound evidence for connector return/protocol-net sharing."""

from __future__ import annotations

from collections import defaultdict
from collections.abc import Set as AbstractSet
from dataclasses import dataclass

from .bus_signal_pairs import (
    ethernet_data_pair_function_role,
    ethernet_management_function_role,
    usb_c_superspeed_lane_function_role,
    usb_data_function_identity,
    usb_superspeed_function_identity,
)
from .bus_signal_roles import can_function_role, i2c_signal_role, i3c_signal_identity, usb_c_cc_role
from .can_signal_functions import can_signal_role_and_channel
from .connector_coverage import source_matched_connector_pin_evidence
from .connector_coverage_models import ConnectorCoverageReport
from .connector_identity import connector_candidate_references, is_return_function
from .design_lint_rule_types import DesignLintRuleId
from .design_lint_types import Candidate, CandidateEvidenceProjection
from .model_primitives import Digest
from .netlist_contract_models import NetlistContract
from .netlist_pin_assignments import NetlistPinNetIndex, netlist_pin_net_index
from .rs485_data_functions import explicit_rs485_transceiver_identity, rs485_data_pin_role
from .serial_participants import serial_function_role_and_channel
from .spi_participants import spi_signal_role_and_channel

RULE_ID: DesignLintRuleId = "connector.return_pin_shares_protocol_signal_net"
REVIEW_MESSAGE = (
    "A fitted connector return contact shares one schematic net with a pin whose "
    "native function identifies a supported protocol signal. Review the approved "
    "pinout and intended connection. Native function text is a review clue; this "
    "check does not establish the pinout, required isolation, PCB copper path, "
    "or off-board behavior."
)


@dataclass(frozen=True, slots=True)
class ConnectorProtocolSignalRoleEvidence:
    """One exact native pin function and its recognized protocol role."""

    pin: str
    native_function: str
    protocol_role: str


def connector_mapped_return_signal_nets(
    observed: NetlistContract,
    coverage: ConnectorCoverageReport | None,
) -> frozenset[str]:
    """Return nets already owned by complete, current mapped contact evidence."""
    if coverage is None:
        return frozenset()
    roles_by_net: dict[str, set[str]] = defaultdict(set)
    for mapped in source_matched_connector_pin_evidence(observed, coverage).values():
        if (
            mapped.role in {"return", "signal"}
            and mapped.unconnected_reason is None
            and len(mapped.nets) == 1
        ):
            roles_by_net[mapped.nets[0]].add(mapped.role)
    return frozenset(net for net, roles in roles_by_net.items() if roles == {"return", "signal"})


def protocol_signal_role(
    function: str,
    reference: str,
    connector_references: AbstractSet[str],
    observed: NetlistContract,
) -> str | None:
    """Use exact protocol-role recognizers instead of net-name guesses."""
    if (role := i2c_signal_role(function)) is not None:
        return f"I2C {role}"
    if (identity := i3c_signal_identity(function)) is not None:
        return f"I3C {identity.role}"
    if (role := can_function_role(function)) is not None:
        return f"CAN {role}"
    if (role_channel := can_signal_role_and_channel(function)) is not None:
        return f"CAN {role_channel[0].upper()} {role_channel[1]}"
    if (role_channel := serial_function_role_and_channel(function)) is not None:
        return f"UART {role_channel[0].upper()} {role_channel[1]}"
    if (role_channel := spi_signal_role_and_channel(function)) is not None:
        return f"SPI {role_channel[0]} {role_channel[1]}"
    if (role := ethernet_data_pair_function_role(function)) is not None:
        return f"Ethernet {role[0]} {role[1]}"
    if (role := ethernet_management_function_role(function)) is not None:
        return f"Ethernet management {role}"
    if (identity := usb_data_function_identity(function)) is not None:
        return f"USB data {identity[0] or 'unindexed'} {identity[1]}"
    if (identity := usb_superspeed_function_identity(function)) is not None:
        return f"{identity[0]} {identity[1]}"
    if (role := usb_c_superspeed_lane_function_role(function)) is not None:
        return f"{role[0]} {role[1]}"
    if (role := usb_c_cc_role(function)) is not None:
        return f"USB-C {role}"
    if reference.casefold() not in connector_references:
        transceiver = explicit_rs485_transceiver_identity(observed, reference)
        if transceiver is not None and (role := rs485_data_pin_role(function)) is not None:
            return f"RS-485 {role.upper()}"
    return None


@dataclass(frozen=True, slots=True)
class ConnectorReturnProtocolSignalSource:
    """Retain the exact source records behind one return/signal sharing candidate."""

    observed: NetlistContract
    connector_coverage: ConnectorCoverageReport | None
    reviewed_connector_references: tuple[str, ...]
    netlist_sha256: Digest | None
    assigned_net: str
    return_pins: tuple[str, ...]
    signal_roles: tuple[ConnectorProtocolSignalRoleEvidence, ...]

    def __post_init__(self) -> None:
        object.__setattr__(
            self,
            "reviewed_connector_references",
            tuple(self.reviewed_connector_references),
        )
        object.__setattr__(self, "return_pins", tuple(self.return_pins))
        object.__setattr__(self, "signal_roles", tuple(self.signal_roles))
        if not self.return_pins or not self.signal_roles:
            raise ValueError("Connector return/signal evidence requires both pin groups")
        if len(set(self.return_pins)) != len(self.return_pins):
            raise ValueError("Connector return pins must be unique")
        signal_pins = tuple(item.pin for item in self.signal_roles)
        if len(set(signal_pins)) != len(signal_pins):
            raise ValueError("Protocol signal pins must be unique")

        connector_references = {
            reference.casefold()
            for reference in connector_candidate_references(
                self.observed,
                self.reviewed_connector_references,
            )
        }
        dnp_references = {reference.casefold() for reference in self.observed.dnp_components}
        nets_by_pin: NetlistPinNetIndex = netlist_pin_net_index(self.observed)
        for pin in self.return_pins:
            reference, separator, _number = pin.rpartition(".")
            function = self.observed.pin_functions.get(pin)
            if (
                not separator
                or reference not in self.observed.component_symbols
                or reference.casefold() not in connector_references
                or reference.casefold() in dnp_references
                or function is None
                or not is_return_function(function)
            ):
                raise ValueError(
                    "Connector return pins must match a current fitted return function"
                )
            assigned_nets = nets_by_pin.get(pin.casefold())
            if (
                assigned_nets is None
                or len(assigned_nets) != 1
                or self.assigned_net not in assigned_nets
            ):
                raise ValueError("Connector return assignment must match one current exported net")

        for role_evidence in self.signal_roles:
            pin = role_evidence.pin
            reference, separator, _number = pin.rpartition(".")
            function = self.observed.pin_functions.get(pin)
            if (
                not separator
                or reference not in self.observed.component_symbols
                or reference.casefold() in dnp_references
                or function is None
                or function != role_evidence.native_function
            ):
                raise ValueError("Protocol signal must match a current fitted native pin function")
            assigned_nets = nets_by_pin.get(pin.casefold())
            if (
                assigned_nets is None
                or len(assigned_nets) != 1
                or self.assigned_net not in assigned_nets
            ):
                raise ValueError("Protocol signal assignment must match one current exported net")
            current_role = protocol_signal_role(
                function,
                reference,
                connector_references,
                self.observed,
            )
            if current_role != role_evidence.protocol_role:
                raise ValueError("Protocol signal role must match the current native function")

        if self.assigned_net in connector_mapped_return_signal_nets(
            self.observed,
            self.connector_coverage,
        ):
            raise ValueError("Mapped return/signal net must remain with the mapped contact rule")

    @property
    def subject(self) -> str:
        """Render the established candidate subject from retained source pins."""
        signal_pins = tuple(item.pin for item in self.signal_roles)
        return (
            f"connector return pins {', '.join(self.return_pins)} and protocol signal pins "
            f"{', '.join(signal_pins)} share native net {self.assigned_net}"
        )


def project_connector_return_protocol_signal_evidence(
    source: ConnectorReturnProtocolSignalSource,
) -> CandidateEvidenceProjection:
    """Project the validated net and role records into stable report fields."""
    signal_pins = tuple(item.pin for item in source.signal_roles)
    role_evidence = tuple(
        f"{item.pin}: native_function={item.native_function}; protocol_role={item.protocol_role}"
        for item in source.signal_roles
    )
    return CandidateEvidenceProjection(
        rule_id=RULE_ID,
        evidence={
            "assigned_net": (source.assigned_net,),
            "return_pins": source.return_pins,
            "signal_pins": signal_pins,
            "signal_pin_roles": role_evidence,
        },
    )


@dataclass(frozen=True, slots=True)
class ConnectorReturnProtocolSignalCandidate(Candidate):
    """Candidate whose report projection is checked against retained source evidence."""

    source_evidence: ConnectorReturnProtocolSignalSource

    @classmethod
    def from_source_evidence(
        cls,
        source_evidence: ConnectorReturnProtocolSignalSource,
    ) -> ConnectorReturnProtocolSignalCandidate:
        projection = project_connector_return_protocol_signal_evidence(source_evidence)
        return cls(
            rule_id=projection.rule_id,
            subject=source_evidence.subject,
            message=REVIEW_MESSAGE,
            evidence=projection.evidence,
            source_evidence=source_evidence,
        )

    def __post_init__(self) -> None:
        Candidate.__post_init__(self)
        projection = project_connector_return_protocol_signal_evidence(self.source_evidence)
        if (
            self.rule_id != projection.rule_id
            or self.subject != self.source_evidence.subject
            or self.message != REVIEW_MESSAGE
            or self.evidence != projection.evidence
        ):
            raise ValueError("Connector return/signal candidate must match its retained source")
