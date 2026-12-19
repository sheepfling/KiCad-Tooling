"""Source-bound evidence and stable projection for connector return/signal findings."""

from __future__ import annotations

from collections import defaultdict
from dataclasses import dataclass

from .casefold_mapping_lookup import casefolded_unique_index
from .connector_coverage import source_matched_connector_pin_evidence
from .connector_coverage_models import ConnectorCoverageReport
from .connector_identity import connector_candidate_references, is_return_function
from .connector_return_signal_roles import connector_return_protocol_signal_role
from .design_lint_types import Candidate, CandidateEvidenceProjection
from .native_pin_evidence import reliable_native_pin_assignments
from .netlist_contract_models import NetlistContract

_RULE_ID = "connector.return_pin_shares_protocol_signal_net"


@dataclass(frozen=True, slots=True)
class ConnectorReturnProtocolSignalEvidence:
    """One source pin and the exact recognized protocol role used by the finding."""

    pin: str
    native_function: str
    protocol_role: str

    def __post_init__(self) -> None:
        if (
            not self.pin.strip()
            or not self.native_function.strip()
            or not self.protocol_role.strip()
        ):
            raise ValueError("Connector protocol-signal evidence requires pin, function, and role")


@dataclass(frozen=True, slots=True)
class ConnectorReturnSignalNetEvidence:
    """A connector return/signal sharing observation bound to its exact netlist inputs."""

    observed: NetlistContract
    connector_coverage: ConnectorCoverageReport | None
    reviewed_connector_references: tuple[str, ...]
    assigned_net: str
    return_pins: tuple[str, ...]
    signal_roles: tuple[ConnectorReturnProtocolSignalEvidence, ...]

    def __post_init__(self) -> None:
        object.__setattr__(
            self,
            "reviewed_connector_references",
            tuple(self.reviewed_connector_references),
        )
        object.__setattr__(self, "return_pins", tuple(self.return_pins))
        object.__setattr__(self, "signal_roles", tuple(self.signal_roles))
        self.validate_current_source()

    @property
    def subject(self) -> str:
        self.validate_current_source()
        signal_pins = tuple(item.pin for item in self.signal_roles)
        return (
            f"connector return pins {', '.join(self.return_pins)} and protocol signal pins "
            f"{', '.join(signal_pins)} share native net {self.assigned_net}"
        )

    def validate_current_source(self) -> None:
        """Recheck selected pins, fitted scope, role labels, and mapped-rule precedence."""
        if not self.assigned_net.strip() or not self.return_pins or not self.signal_roles:
            raise ValueError("Connector return/signal evidence requires a net and both pin roles")
        observed = getattr(self, "observed", None)
        coverage = getattr(self, "connector_coverage", None)
        if not isinstance(observed, NetlistContract):
            raise TypeError("Connector return/signal evidence requires a native netlist contract")
        if coverage is not None and not isinstance(coverage, ConnectorCoverageReport):
            raise TypeError("Connector return/signal coverage must use its typed report model")

        canonical_returns = tuple(sorted(set(self.return_pins), key=str.casefold))
        expected_signals = tuple(sorted(self.signal_roles, key=lambda item: item.pin.casefold()))
        if self.return_pins != canonical_returns:
            raise ValueError("Connector return pins must be unique and deterministically ordered")
        if self.signal_roles != expected_signals:
            raise ValueError("Connector signal roles must be unique and deterministically ordered")

        connector_references = {
            reference.casefold()
            for reference in connector_candidate_references(
                observed, self.reviewed_connector_references
            )
        }
        dnp_references = {reference.casefold() for reference in observed.dnp_components}
        symbols = casefolded_unique_index(observed.component_symbols)
        functions = casefolded_unique_index(observed.pin_functions)
        reliable = reliable_native_pin_assignments(observed, exact_net_names=True)
        nets_by_pin: dict[str, set[str]] = defaultdict(set)
        for net, pins in observed.nets.items():
            for pin in pins:
                nets_by_pin[pin.casefold()].add(net)

        return_pin_keys = {pin.casefold() for pin in self.return_pins}
        signal_pin_keys = {item.pin.casefold() for item in self.signal_roles}
        if return_pin_keys & signal_pin_keys:
            raise ValueError("Connector return and protocol-signal evidence must use distinct pins")

        for pin in self.return_pins:
            reference, separator, _number = pin.rpartition(".")
            if (
                not separator
                or reference.casefold() not in connector_references
                or reference.casefold() in dnp_references
                or reference not in observed.component_symbols
                or reference.casefold() not in symbols
                or pin.casefold() not in functions
                or reliable.get(pin.casefold()) != self.assigned_net
                or not is_return_function(observed.pin_functions.get(pin, ""))
                or nets_by_pin.get(pin.casefold()) != {self.assigned_net}
            ):
                raise ValueError("Connector return pin must match its fitted native source")

        for signal in self.signal_roles:
            reference, separator, _number = signal.pin.rpartition(".")
            current_function = observed.pin_functions.get(signal.pin)
            if (
                not separator
                or reference.casefold() in dnp_references
                or reference not in observed.component_symbols
                or reference.casefold() not in symbols
                or signal.pin.casefold() not in functions
                or reliable.get(signal.pin.casefold()) != self.assigned_net
                or current_function != signal.native_function
                or nets_by_pin.get(signal.pin.casefold()) != {self.assigned_net}
                or connector_return_protocol_signal_role(
                    signal.native_function, reference, connector_references, observed
                )
                != signal.protocol_role
            ):
                raise ValueError("Connector protocol-signal evidence must match its native source")

        source_return_pins: set[str] = set()
        expected_signals_by_pin: dict[str, ConnectorReturnProtocolSignalEvidence] = {}
        for pin, function in sorted(observed.pin_functions.items()):
            reference, separator, _number = pin.rpartition(".")
            if (
                not separator
                or reference.casefold() in dnp_references
                or reference not in observed.component_symbols
                or reference.casefold() not in symbols
                or functions.get(pin.casefold()) != function
                or reliable.get(pin.casefold()) != self.assigned_net
                or nets_by_pin.get(pin.casefold()) != {self.assigned_net}
            ):
                continue
            if reference.casefold() in connector_references and is_return_function(function):
                source_return_pins.add(pin)
            role = connector_return_protocol_signal_role(
                function, reference, connector_references, observed
            )
            if role is not None:
                expected_signals_by_pin[pin] = ConnectorReturnProtocolSignalEvidence(
                    pin=pin,
                    native_function=function,
                    protocol_role=role,
                )

        source_returns = tuple(sorted(source_return_pins, key=str.casefold))
        source_signals = tuple(
            expected_signals_by_pin[pin]
            for pin in sorted(expected_signals_by_pin, key=str.casefold)
        )
        if self.return_pins != source_returns:
            raise ValueError(
                "Connector return evidence must include every source pin on the shared net"
            )
        if self.signal_roles != source_signals:
            raise ValueError(
                "Connector signal evidence must include every source role on the shared net"
            )

        if self.assigned_net in mapped_connector_return_signal_nets(observed, coverage):
            raise ValueError("Mapped connector return/signal evidence owns this shared net")


def mapped_connector_return_signal_nets(
    observed: NetlistContract,
    coverage: ConnectorCoverageReport | None,
) -> frozenset[str]:
    """Return nets already covered by source-matched connector return and signal roles."""
    roles_by_net: dict[str, set[str]] = defaultdict(set)
    for mapped in source_matched_connector_pin_evidence(observed, coverage).values():
        if (
            mapped.role in {"return", "signal"}
            and mapped.unconnected_reason is None
            and len(mapped.nets) == 1
        ):
            roles_by_net[mapped.nets[0]].add(mapped.role)
    return frozenset(net for net, roles in roles_by_net.items() if roles == {"return", "signal"})


def project_connector_return_signal_net_evidence(
    source: ConnectorReturnSignalNetEvidence,
) -> CandidateEvidenceProjection:
    """Project the validated source into the existing report evidence mapping."""
    source.validate_current_source()
    return CandidateEvidenceProjection(
        rule_id=_RULE_ID,
        evidence={
            "assigned_net": (source.assigned_net,),
            "return_pins": source.return_pins,
            "signal_pins": tuple(item.pin for item in source.signal_roles),
            "signal_pin_roles": tuple(
                f"{item.pin}: native_function={item.native_function}; "
                f"protocol_role={item.protocol_role}"
                for item in source.signal_roles
            ),
        },
    )


@dataclass(frozen=True, slots=True)
class ConnectorReturnSignalNetCandidate(Candidate):
    """Candidate retaining the netlist-backed connector return/signal evidence."""

    source_evidence: ConnectorReturnSignalNetEvidence

    @classmethod
    def from_source_evidence(
        cls,
        source_evidence: ConnectorReturnSignalNetEvidence,
        *,
        message: str,
    ) -> ConnectorReturnSignalNetCandidate:
        projection = project_connector_return_signal_net_evidence(source_evidence)
        return cls(
            rule_id=projection.rule_id,
            subject=source_evidence.subject,
            message=message,
            evidence=projection.evidence,
            source_evidence=source_evidence,
        )

    def __post_init__(self) -> None:
        Candidate.__post_init__(self)
        projection = project_connector_return_signal_net_evidence(self.source_evidence)
        if (
            self.rule_id != projection.rule_id
            or self.subject != self.source_evidence.subject
            or self.evidence != projection.evidence
        ):
            raise ValueError("Connector return/signal candidate must match its typed source")
