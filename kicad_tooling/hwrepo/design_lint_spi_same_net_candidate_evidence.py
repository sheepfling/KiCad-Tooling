"""Typed source evidence for SPI same-net candidate variants."""

from __future__ import annotations

from dataclasses import dataclass, field
from typing import Literal, TypeAlias

from .design_lint_rule_types import DesignLintRuleId
from .design_lint_types import Candidate, CandidateEvidenceProjection
from .netlist_contract_models import NetlistContract
from .return_nets import is_return_like_net_name
from .spi_participants import SpiSignalRole
from .spi_role_assignments import (
    SpiRoleAssignmentGroup,
    SpiRolePinAssignment,
    spi_channel_label,
    spi_role_assignment_groups,
)

SPI_DATA_ROLES_SAME_NET_RULE_ID: DesignLintRuleId = "bus.spi_data_input_output_same_net"
SPI_CLOCK_DATA_SAME_NET_RULE_ID: DesignLintRuleId = "bus.spi_clock_control_data_same_net"
SPI_CLOCK_SELECT_SAME_NET_RULE_ID: DesignLintRuleId = "bus.spi_clock_chip_select_same_net"
SPI_SHARED_CHIP_SELECT_RULE_ID: DesignLintRuleId = "bus.spi_chip_select_inputs_share_net"
SPI_SHARED_DATA_OUTPUTS_RULE_ID: DesignLintRuleId = "bus.spi_data_outputs_share_net"
SPI_SHARED_DATA_OUTPUT_TYPES = frozenset({"output", "tri_state", "bidirectional", "passive"})

SpiControlRole = Literal["clock", "chip_select"]
SpiDataRole = Literal["data_input", "data_output"]


def _require_source_netlist_unchanged(observed: NetlistContract, source_netlist: str) -> None:
    if observed.model_dump_json() != source_netlist:
        raise ValueError("SPI shared-net evidence is stale against the source netlist")


def _require_current_group(
    observed: NetlistContract,
    group: SpiRoleAssignmentGroup,
) -> None:
    matches = tuple(
        current
        for current in spi_role_assignment_groups(observed)
        if current.reference.casefold() == group.reference.casefold()
        and current.channel == group.channel
    )
    if len(matches) != 1 or matches[0] != group:
        raise ValueError("SPI role group must match the current native netlist")


def _require_role_endpoint(
    group: SpiRoleAssignmentGroup,
    role: SpiSignalRole,
    endpoint: SpiRolePinAssignment,
) -> None:
    matches = group.roles.get(role, ())
    if len(matches) != 1 or matches[0] != endpoint:
        raise ValueError("SPI evidence requires one current endpoint for each selected role")
    if not endpoint.in_component_inventory or len(endpoint.nets) != 1:
        raise ValueError("SPI evidence requires an inventoried pin with one exact net")


def _require_non_output_conflict(
    left: SpiRolePinAssignment,
    right: SpiRolePinAssignment,
) -> None:
    if left.electrical_type == right.electrical_type == "output":
        raise ValueError("Two native SPI outputs are excluded from same-net findings")


def spi_role_groups_for_exact_net(
    observed: NetlistContract,
    role: SpiSignalRole,
    net: str,
    *,
    require_inventory: bool = False,
    exclude_return_like: bool = False,
) -> tuple[SpiRoleAssignmentGroup, ...]:
    """Select current SPI role groups with one assignment matching an exact net."""
    if not net.strip() or (exclude_return_like and is_return_like_net_name(net)):
        return ()
    return tuple(
        group
        for group in spi_role_assignment_groups(observed)
        if any(
            len(endpoint.nets) == 1
            and endpoint.nets[0].strip()
            and endpoint.nets[0].casefold() == net.casefold()
            and (not require_inventory or endpoint.in_component_inventory)
            for endpoint in group.roles.get(role, ())
        )
    )


def _selected_role_assignments(
    groups: tuple[SpiRoleAssignmentGroup, ...],
    role: SpiSignalRole,
    net: str,
    *,
    require_inventory: bool = False,
) -> tuple[tuple[str, SpiRolePinAssignment], ...]:
    selected = tuple(
        (group.reference, endpoint)
        for group in groups
        for endpoint in group.roles.get(role, ())
        if len(endpoint.nets) == 1
        and endpoint.nets[0].strip()
        and endpoint.nets[0].casefold() == net.casefold()
        and (not require_inventory or endpoint.in_component_inventory)
    )
    return tuple(
        sorted(
            selected,
            key=lambda item: tuple(
                part.casefold()
                for part in (
                    item[0],
                    item[1].pin,
                    item[1].function,
                    item[1].electrical_type,
                )
            ),
        )
    )


def _require_role_groups_for_exact_net(
    observed: NetlistContract,
    groups: tuple[SpiRoleAssignmentGroup, ...],
    role: SpiSignalRole,
    net: str,
    *,
    require_inventory: bool = False,
    exclude_return_like: bool = False,
) -> None:
    current = spi_role_groups_for_exact_net(
        observed,
        role,
        net,
        require_inventory=require_inventory,
        exclude_return_like=exclude_return_like,
    )
    if groups != current:
        raise ValueError("SPI shared-net groups must match current native role assignments")


def _require_one_net_spelling(
    endpoints: tuple[tuple[str, SpiRolePinAssignment], ...],
    net: str,
) -> None:
    if {endpoint.nets[0] for _reference, endpoint in endpoints} != {net}:
        raise ValueError("SPI shared-net evidence must preserve one exact native net spelling")


def _require_one_endpoint_per_reference(
    endpoints: tuple[tuple[str, SpiRolePinAssignment], ...],
    *,
    minimum: int,
) -> None:
    by_reference: dict[str, list[SpiRolePinAssignment]] = {}
    for reference, endpoint in endpoints:
        by_reference.setdefault(reference.casefold(), []).append(endpoint)
    if len(by_reference) < minimum or any(len(items) != 1 for items in by_reference.values()):
        raise ValueError("SPI shared-net evidence requires one selected endpoint per component")


@dataclass(frozen=True, slots=True)
class SpiDataRolesSameNetEvidence:
    """One fitted SPI IC data-input/output pair on one exact native net."""

    observed: NetlistContract
    group: SpiRoleAssignmentGroup
    input_data: SpiRolePinAssignment
    output_data: SpiRolePinAssignment
    net: str

    def __post_init__(self) -> None:
        _require_current_group(self.observed, self.group)
        _require_role_endpoint(self.group, "data_input", self.input_data)
        _require_role_endpoint(self.group, "data_output", self.output_data)
        if self.input_data.nets[0] != self.net:
            raise ValueError("SPI data evidence must preserve the input pin's native net name")
        if self.input_data.nets[0] != self.output_data.nets[0]:
            raise ValueError("SPI data endpoints must resolve to the same native net")
        _require_non_output_conflict(self.input_data, self.output_data)


@dataclass(frozen=True, slots=True)
class SpiClockDataSameNetEvidence:
    """One fitted SPI control and data pair on one exact native net."""

    observed: NetlistContract
    group: SpiRoleAssignmentGroup
    control_role: SpiControlRole
    data_role: SpiDataRole
    control: SpiRolePinAssignment
    data: SpiRolePinAssignment
    net: str

    def __post_init__(self) -> None:
        _require_current_group(self.observed, self.group)
        _require_role_endpoint(self.group, self.control_role, self.control)
        _require_role_endpoint(self.group, self.data_role, self.data)
        if self.control.nets[0] != self.net or self.data.nets[0] != self.net:
            raise ValueError("SPI control/data evidence must match both exact native assignments")
        _require_non_output_conflict(self.control, self.data)


@dataclass(frozen=True, slots=True)
class SpiClockSelectSameNetEvidence:
    """One fitted SPI clock and chip-select pair on one exact native net."""

    observed: NetlistContract
    group: SpiRoleAssignmentGroup
    clock: SpiRolePinAssignment
    chip_select: SpiRolePinAssignment
    net: str

    def __post_init__(self) -> None:
        _require_current_group(self.observed, self.group)
        _require_role_endpoint(self.group, "clock", self.clock)
        _require_role_endpoint(self.group, "chip_select", self.chip_select)
        if self.clock.nets[0] != self.net or self.chip_select.nets[0] != self.net:
            raise ValueError("SPI clock/select evidence must match both exact native assignments")
        _require_non_output_conflict(self.clock, self.chip_select)


@dataclass(frozen=True, slots=True)
class SpiSharedChipSelectInputsEvidence:
    """Fitted SPI chip-select inputs sharing one exact native net."""

    observed: NetlistContract
    groups: tuple[SpiRoleAssignmentGroup, ...]
    net: str
    source_netlist: str = field(init=False, repr=False, compare=False)

    def __post_init__(self) -> None:
        source_netlist = self.observed.model_dump_json()
        _require_role_groups_for_exact_net(
            self.observed, self.groups, "chip_select", self.net, require_inventory=True
        )
        endpoints = _selected_role_assignments(
            self.groups, "chip_select", self.net, require_inventory=True
        )
        _require_one_net_spelling(endpoints, self.net)
        inputs = tuple(
            (reference, endpoint)
            for reference, endpoint in endpoints
            if endpoint.in_component_inventory and endpoint.electrical_type == "input"
        )
        outputs = tuple(
            endpoint
            for _reference, endpoint in endpoints
            if endpoint.in_component_inventory and endpoint.electrical_type == "output"
        )
        _require_one_endpoint_per_reference(inputs, minimum=2)
        if len(outputs) >= 2:
            raise ValueError("Two native SPI chip-select outputs are excluded from findings")
        if self.observed.model_dump_json() != source_netlist:
            raise ValueError("SPI shared-net source changed during evidence capture")
        object.__setattr__(self, "source_netlist", source_netlist)

    def validate_source(self) -> None:
        """Reject projection after the retained native netlist has changed."""
        _require_source_netlist_unchanged(self.observed, self.source_netlist)


@dataclass(frozen=True, slots=True)
class SpiSharedDataOutputsEvidence:
    """Fitted SPI data-output endpoints sharing one exact native net."""

    observed: NetlistContract
    groups: tuple[SpiRoleAssignmentGroup, ...]
    net: str
    source_netlist: str = field(init=False, repr=False, compare=False)

    def __post_init__(self) -> None:
        source_netlist = self.observed.model_dump_json()
        _require_role_groups_for_exact_net(
            self.observed,
            self.groups,
            "data_output",
            self.net,
            exclude_return_like=True,
        )
        endpoints = _selected_role_assignments(self.groups, "data_output", self.net)
        _require_one_net_spelling(endpoints, self.net)
        if is_return_like_net_name(self.net):
            raise ValueError("SPI data-output findings exclude return-like net names")
        if any(not endpoint.in_component_inventory for _reference, endpoint in endpoints):
            raise ValueError("SPI data-output evidence requires complete component pin inventory")
        if any(
            endpoint.electrical_type != "input"
            and endpoint.electrical_type not in SPI_SHARED_DATA_OUTPUT_TYPES
            for _reference, endpoint in endpoints
        ):
            raise ValueError("SPI data-output evidence requires supported native electrical types")
        counted = tuple(
            (reference, endpoint)
            for reference, endpoint in endpoints
            if endpoint.electrical_type != "input"
        )
        _require_one_endpoint_per_reference(counted, minimum=2)
        if sum(endpoint.electrical_type == "output" for _reference, endpoint in counted) >= 2:
            raise ValueError("Two native SPI data outputs are excluded from same-net findings")
        if self.observed.model_dump_json() != source_netlist:
            raise ValueError("SPI shared-net source changed during evidence capture")
        object.__setattr__(self, "source_netlist", source_netlist)

    def validate_source(self) -> None:
        """Reject projection after the retained native netlist has changed."""
        _require_source_netlist_unchanged(self.observed, self.source_netlist)


SpiSameNetEvidence: TypeAlias = (
    SpiDataRolesSameNetEvidence
    | SpiClockDataSameNetEvidence
    | SpiClockSelectSameNetEvidence
    | SpiSharedChipSelectInputsEvidence
    | SpiSharedDataOutputsEvidence
)


def project_spi_same_net_evidence(
    source: SpiSameNetEvidence,
) -> CandidateEvidenceProjection:
    """Project typed SPI source variants into their established report fields."""
    if isinstance(source, SpiDataRolesSameNetEvidence):
        channel = spi_channel_label(source.group.channel)
        return CandidateEvidenceProjection(
            rule_id=SPI_DATA_ROLES_SAME_NET_RULE_ID,
            evidence={
                "component": (source.group.reference,),
                "channel": (channel,),
                "controller_to_peripheral_pin": (source.input_data.pin,),
                "controller_to_peripheral_function": (source.input_data.function,),
                "controller_to_peripheral_type": (source.input_data.electrical_type,),
                "peripheral_to_controller_pin": (source.output_data.pin,),
                "peripheral_to_controller_function": (source.output_data.function,),
                "peripheral_to_controller_type": (source.output_data.electrical_type,),
                "net": (source.net,),
            },
        )
    if isinstance(source, SpiClockDataSameNetEvidence):
        channel = spi_channel_label(source.group.channel)
        return CandidateEvidenceProjection(
            rule_id=SPI_CLOCK_DATA_SAME_NET_RULE_ID,
            evidence={
                "component": (source.group.reference,),
                "channel": (channel,),
                "spi_role_pin": (source.control.pin,),
                "spi_role": (source.control_role,),
                "spi_function": (source.control.function,),
                "spi_electrical_type": (source.control.electrical_type,),
                "data_pin": (source.data.pin,),
                "data_role": (source.data_role,),
                "data_function": (source.data.function,),
                "data_electrical_type": (source.data.electrical_type,),
                "net": (source.net,),
            },
        )
    if isinstance(source, SpiSharedChipSelectInputsEvidence):
        source.validate_source()
        endpoints = tuple(
            (reference, endpoint)
            for reference, endpoint in _selected_role_assignments(
                source.groups, "chip_select", source.net, require_inventory=True
            )
            if endpoint.in_component_inventory and endpoint.electrical_type == "input"
        )
        references = tuple(
            sorted({reference for reference, _endpoint in endpoints}, key=str.casefold)
        )
        return CandidateEvidenceProjection(
            rule_id=SPI_SHARED_CHIP_SELECT_RULE_ID,
            evidence={
                "components": references,
                "functions": tuple(
                    sorted(
                        (endpoint.function for _reference, endpoint in endpoints), key=str.casefold
                    )
                ),
                "pins": tuple(
                    sorted((endpoint.pin for _reference, endpoint in endpoints), key=str.casefold)
                ),
                "pin_types": tuple("input" for _endpoint in endpoints),
                "net": (source.net,),
            },
        )
    if isinstance(source, SpiSharedDataOutputsEvidence):
        source.validate_source()
        endpoints = tuple(
            (reference, endpoint)
            for reference, endpoint in _selected_role_assignments(
                source.groups, "data_output", source.net
            )
            if endpoint.electrical_type != "input"
        )
        references = tuple(
            sorted({reference for reference, _endpoint in endpoints}, key=str.casefold)
        )
        return CandidateEvidenceProjection(
            rule_id=SPI_SHARED_DATA_OUTPUTS_RULE_ID,
            evidence={
                "components": references,
                "functions": tuple(
                    sorted(
                        (endpoint.function for _reference, endpoint in endpoints), key=str.casefold
                    )
                ),
                "pins": tuple(
                    sorted((endpoint.pin for _reference, endpoint in endpoints), key=str.casefold)
                ),
                "pin_types": tuple(
                    sorted(
                        (endpoint.electrical_type for _reference, endpoint in endpoints),
                        key=str.casefold,
                    )
                ),
                "net": (source.net,),
            },
        )
    return CandidateEvidenceProjection(
        rule_id=SPI_CLOCK_SELECT_SAME_NET_RULE_ID,
        evidence={
            "component": (source.group.reference,),
            "channel": (spi_channel_label(source.group.channel),),
            "clock_pin": (source.clock.pin,),
            "clock_function": (source.clock.function,),
            "clock_electrical_type": (source.clock.electrical_type,),
            "chip_select_pin": (source.chip_select.pin,),
            "chip_select_function": (source.chip_select.function,),
            "chip_select_electrical_type": (source.chip_select.electrical_type,),
            "net": (source.net,),
        },
    )


@dataclass(frozen=True, slots=True)
class SpiSameNetCandidate(Candidate):
    """Candidate whose SPI role pair remains bound to its native netlist."""

    source_evidence: SpiSameNetEvidence

    @classmethod
    def from_source_evidence(
        cls,
        source_evidence: SpiSameNetEvidence,
        *,
        subject: str,
        message: str,
    ) -> SpiSameNetCandidate:
        projection = project_spi_same_net_evidence(source_evidence)
        return cls(
            rule_id=projection.rule_id,
            subject=subject,
            message=message,
            evidence=projection.evidence,
            source_evidence=source_evidence,
        )

    def __post_init__(self) -> None:
        Candidate.__post_init__(self)
        projection = project_spi_same_net_evidence(self.source_evidence)
        if self.rule_id != projection.rule_id or self.evidence != projection.evidence:
            raise ValueError("SPI same-net fields must match their typed source projection")
