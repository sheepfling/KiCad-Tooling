"""Typed source evidence for SPI chip-select inputs sharing one net."""

from __future__ import annotations

from dataclasses import dataclass

from .design_lint_rule_types import DesignLintRuleId
from .design_lint_types import Candidate, CandidateEvidenceProjection
from .model_primitives import Digest
from .netlist_contract_models import NetlistContract
from .spi_participants import is_spi_chip_select_function
from .spi_role_assignments import (
    SpiRoleAssignmentGroup,
    SpiRolePinAssignment,
    spi_role_assignment_groups,
)

SPI_SHARED_CHIP_SELECT_RULE_ID: DesignLintRuleId = "bus.spi_chip_select_inputs_share_net"


@dataclass(frozen=True, slots=True)
class SpiSharedChipSelectEndpoint:
    """One current native chip-select assignment on a fitted SPI IC."""

    group: SpiRoleAssignmentGroup
    assignment: SpiRolePinAssignment

    @property
    def reference(self) -> str:
        return self.group.reference


@dataclass(frozen=True, slots=True)
class SpiSharedChipSelectNetAssignments:
    """Every supported native chip-select assignment and spelling for one net."""

    net_key: str
    display_names: tuple[str, ...]
    endpoints: tuple[SpiSharedChipSelectEndpoint, ...]

    def __post_init__(self) -> None:
        if not self.net_key or not self.display_names or not self.endpoints:
            raise ValueError("SPI chip-select net source requires assigned endpoint evidence")
        if any(name.casefold() != self.net_key for name in self.display_names):
            raise ValueError("SPI chip-select net spellings must share one case-folded key")
        if len(set(self.display_names)) != len(self.display_names):
            raise ValueError("SPI chip-select net spellings must be unique")

    @property
    def input_endpoints(self) -> tuple[SpiSharedChipSelectEndpoint, ...]:
        unique = {
            (item.reference, item.assignment.pin, item.assignment.function): item
            for item in self.endpoints
            if item.assignment.electrical_type == "input"
        }
        return tuple(
            sorted(
                unique.values(),
                key=lambda item: tuple(
                    part.casefold()
                    for part in (
                        item.reference,
                        item.assignment.pin,
                        item.assignment.function,
                    )
                ),
            )
        )

    @property
    def output_pin_keys(self) -> frozenset[str]:
        return frozenset(
            item.assignment.pin.casefold()
            for item in self.endpoints
            if item.assignment.electrical_type == "output"
        )


def spi_shared_chip_select_net_assignments(
    observed: NetlistContract,
) -> tuple[SpiSharedChipSelectNetAssignments, ...]:
    """Group current, inventoried chip-select assignments by case-folded net."""
    display_names_by_net: dict[str, set[str]] = {}
    endpoints_by_net: dict[str, list[SpiSharedChipSelectEndpoint]] = {}
    for group in spi_role_assignment_groups(observed):
        for assignment in group.roles.get("chip_select", ()):
            if (
                not is_spi_chip_select_function(assignment.function)
                or not assignment.in_component_inventory
                or assignment.pin.rpartition(".")[2]
                not in observed.component_pin_numbers.get(group.reference, ())
                or len(assignment.nets) != 1
            ):
                continue
            net = assignment.nets[0]
            if not net.strip():
                continue
            key = net.casefold()
            display_names_by_net.setdefault(key, set()).add(net)
            endpoints_by_net.setdefault(key, []).append(
                SpiSharedChipSelectEndpoint(group=group, assignment=assignment)
            )

    return tuple(
        SpiSharedChipSelectNetAssignments(
            net_key=key,
            display_names=tuple(
                sorted(
                    display_names_by_net[key],
                    key=lambda value: (value.casefold(), value),
                )
            ),
            endpoints=tuple(
                sorted(
                    endpoints_by_net[key],
                    key=lambda item: (
                        item.reference.casefold(),
                        item.assignment.pin.casefold(),
                        item.assignment.function.casefold(),
                        item.assignment.electrical_type.casefold(),
                        item.reference,
                        item.assignment.pin,
                        item.assignment.function,
                        item.assignment.electrical_type,
                    ),
                )
            ),
        )
        for key in sorted(endpoints_by_net)
    )


@dataclass(frozen=True, slots=True)
class SpiSharedChipSelectEvidence:
    """One complete multi-device input group bound to its native netlist."""

    observed: NetlistContract
    netlist_sha256: Digest | None
    assignments: SpiSharedChipSelectNetAssignments
    net: str

    def __post_init__(self) -> None:
        current = tuple(
            source
            for source in spi_shared_chip_select_net_assignments(self.observed)
            if source.net_key == self.assignments.net_key
        )
        if current != (self.assignments,):
            raise ValueError(
                "SPI chip-select assignments must match the complete current net source"
            )
        if self.assignments.net_key != self.net.casefold():
            raise ValueError("SPI chip-select evidence must preserve its exact net spelling")
        if self.assignments.display_names != (self.net,):
            raise ValueError("SPI chip-select evidence requires one exact native net spelling")

        by_reference: dict[str, list[SpiSharedChipSelectEndpoint]] = {}
        for endpoint in self.assignments.input_endpoints:
            by_reference.setdefault(endpoint.reference.casefold(), []).append(endpoint)
        if len(by_reference) < 2 or any(len(items) != 1 for items in by_reference.values()):
            raise ValueError("SPI chip-select evidence requires one input per distinct IC")
        if len(self.assignments.output_pin_keys) >= 2:
            raise ValueError("Two native chip-select outputs are left to ERC")

    @property
    def input_endpoints(self) -> tuple[SpiSharedChipSelectEndpoint, ...]:
        return self.assignments.input_endpoints

    @property
    def components(self) -> tuple[str, ...]:
        return tuple(sorted((item.reference for item in self.input_endpoints), key=str.casefold))

    @property
    def pins(self) -> tuple[str, ...]:
        return tuple(
            sorted((item.assignment.pin for item in self.input_endpoints), key=str.casefold)
        )

    @property
    def functions(self) -> tuple[str, ...]:
        return tuple(
            sorted((item.assignment.function for item in self.input_endpoints), key=str.casefold)
        )

    @property
    def subject(self) -> str:
        return f"{', '.join(self.components)}: SPI chip-select inputs share {self.net}"

    @property
    def message(self) -> str:
        return (
            f"Fitted IC chip-select input pins {', '.join(self.pins)} share one schematic net "
            f"({self.net}). Review whether selecting these devices together is intentional. "
            "Shared chip-select wiring can be deliberate; native function names do not "
            "prove polarity, device role, or required bus topology."
        )


def project_spi_shared_chip_select_evidence(
    source: SpiSharedChipSelectEvidence,
) -> CandidateEvidenceProjection:
    """Project the retained native input group into the existing report fields."""
    return CandidateEvidenceProjection(
        rule_id=SPI_SHARED_CHIP_SELECT_RULE_ID,
        evidence={
            "components": source.components,
            "functions": source.functions,
            "pins": source.pins,
            "pin_types": tuple("input" for _ in source.pins),
            "net": (source.net,),
        },
    )


@dataclass(frozen=True, slots=True)
class SpiSharedChipSelectCandidate(Candidate):
    """Candidate retaining every native chip-select assignment on the net."""

    source_evidence: SpiSharedChipSelectEvidence

    @classmethod
    def from_source_evidence(
        cls,
        source_evidence: SpiSharedChipSelectEvidence,
    ) -> SpiSharedChipSelectCandidate:
        projection = project_spi_shared_chip_select_evidence(source_evidence)
        return cls(
            rule_id=projection.rule_id,
            subject=source_evidence.subject,
            message=source_evidence.message,
            evidence=projection.evidence,
            source_evidence=source_evidence,
        )

    def __post_init__(self) -> None:
        Candidate.__post_init__(self)
        projection = project_spi_shared_chip_select_evidence(self.source_evidence)
        if (
            self.rule_id != projection.rule_id
            or self.subject != self.source_evidence.subject
            or self.message != self.source_evidence.message
            or self.evidence != projection.evidence
        ):
            raise ValueError("SPI chip-select fields must match their typed source projection")
