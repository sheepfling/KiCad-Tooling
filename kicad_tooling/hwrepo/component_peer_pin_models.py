"""Typed coverage model for component peer-pin review."""

from __future__ import annotations

from typing import Literal, assert_never

from pydantic import model_validator

from . import component_peer_pin_open_report_models as peer_open_report_models
from .component_named_power_input_report_models import (
    NAMED_POWER_INPUT_RULE_IDS,
    NamedPowerInputPeerSource,
    validate_named_power_input_source_rows,
)
from .component_peer_pin_source_models import (
    ComponentPeerPinIdentitySource,
    peer_symbols_match_casefolded_identity,
)
from .model_primitives import (
    Digest,
    NetName,
    NonEmptyText,
    NonNegativeCount,
    Reference,
    StrictModel,
)

POWER_INPUT_DIVERGENCE_RULE_IDS = frozenset(
    {
        "component.peer_power_input_assignment_divergence",
        "component.peer_power_input_named_assignment_divergence",
    }
)

ComponentPeerPinRuleId = Literal[
    "component.peer_power_output_unconnected",
    "component.peer_signal_output_unconnected",
    "component.peer_signal_input_unconnected",
    "component.peer_bidirectional_pin_unconnected",
    "component.peer_power_input_assignment_divergence",
    "component.peer_power_input_named_assignment_divergence",
    "component.peer_power_input_named_all_open",
    "component.peer_power_input_open_assignment",
    "component.generic_peer_pin_mixed_open",
    "component.generic_peer_pin_all_open",
    "component.generic_peer_pin_assignment_outlier",
]

UNCONNECTED_PEER_PIN_RULE_IDS: frozenset[ComponentPeerPinRuleId] = frozenset(
    {
        "component.peer_power_output_unconnected",
        "component.peer_signal_output_unconnected",
        "component.peer_signal_input_unconnected",
        "component.peer_bidirectional_pin_unconnected",
    }
)

ComponentPeerUnconnectedPinKind = Literal[
    "power_output",
    "signal_output",
    "signal_input",
    "bidirectional",
]


class ComponentPeerPinAssignmentSource(StrictModel):
    """One exact peer pin and its assigned native net."""

    pin: Reference
    net: NetName


class ComponentPeerPinObservedAssignmentSource(StrictModel):
    """One peer pin and its exact zero-or-one unambiguous native assignments."""

    pin: Reference
    nets: tuple[NetName, ...]

    @model_validator(mode="after")
    def assignment_is_unambiguous(self) -> ComponentPeerPinObservedAssignmentSource:
        if len(self.nets) > 1:
            raise ValueError("Unconnected peer sources require unambiguous pin assignments")
        return self


class ComponentPeerPowerInputAssignmentSource(StrictModel):
    """One generic power-input peer's exact assignment and native function."""

    pin: Reference
    net: NetName
    function: str | None


class ComponentPeerPowerInputIdentitySource(StrictModel):
    """Exact symbol identity and reference for one generic power-input peer."""

    reference: Reference
    symbol: NonEmptyText


class GenericPowerInputDivergenceSource(StrictModel):
    """Source facts needed to reconstruct a generic peer power-input finding."""

    peer_identity_basis: Literal["exact_symbol"]
    peer_identity: NonEmptyText
    peer_symbols: tuple[NonEmptyText, ...]
    components: tuple[ComponentPeerPowerInputIdentitySource, ...]
    pin_number: NonEmptyText
    assignments: tuple[ComponentPeerPowerInputAssignmentSource, ...]

    @model_validator(mode="after")
    def source_rows_match_peer_assignment(self) -> GenericPowerInputDivergenceSource:
        references = tuple(item.reference for item in self.components)
        if len(references) < 2 or len({item.casefold() for item in references}) != len(references):
            raise ValueError("Generic power-input sources require unique peer components")
        if references != tuple(sorted(references, key=str.casefold)):
            raise ValueError("Generic power-input components must be ordered")
        expected_pins = tuple(f"{reference}.{self.pin_number}" for reference in references)
        if tuple(item.pin for item in self.assignments) != expected_pins:
            raise ValueError("Generic power-input assignments must cover the exact peer pins")
        if len({item.pin.casefold() for item in self.assignments}) != len(self.assignments):
            raise ValueError("Generic power-input assignment pins must be unique")
        if len({item.net for item in self.assignments}) < 2:
            raise ValueError("Generic power-input sources require different assigned nets")
        symbols = tuple(
            sorted(
                {item.symbol for item in self.components}, key=lambda item: (item.casefold(), item)
            )
        )
        if self.peer_symbols != symbols:
            raise ValueError("Generic power-input peer symbols must match component identities")
        if not peer_symbols_match_casefolded_identity(self.peer_identity, symbols):
            raise ValueError("Exact-symbol power-input identity must match every peer")
        return self


class ComponentPeerPinAnchorSource(StrictModel):
    """One exact net assignment shared by every peer on a different pin."""

    pins: tuple[Reference, ...]
    net: NetName

    @model_validator(mode="after")
    def anchor_has_multiple_unique_pins(self) -> ComponentPeerPinAnchorSource:
        if len(self.pins) < 2 or len({pin.casefold() for pin in self.pins}) != len(self.pins):
            raise ValueError("Peer-pin anchors require unique pins from multiple peers")
        return self


class ComponentPeerUnconnectedPinSource(StrictModel):
    """Native peer facts needed to rebuild one unconnected-pin review finding."""

    kind: ComponentPeerUnconnectedPinKind
    peer_identity_basis: Literal["exact_symbol", "part_id"]
    peer_identity: NonEmptyText
    peer_symbols: tuple[NonEmptyText, ...]
    components: tuple[ComponentPeerPinIdentitySource, ...]
    pin_number: NonEmptyText
    pin_function: str | None
    electrical_type: NonEmptyText
    assignments: tuple[ComponentPeerPinObservedAssignmentSource, ...]
    shared_anchors: tuple[ComponentPeerPinAnchorSource, ...]
    majority_net: NetName | None
    outlier_pins: tuple[Reference, ...]

    @model_validator(mode="after")
    def retained_facts_form_one_peer_candidate(self) -> ComponentPeerUnconnectedPinSource:
        references = tuple(item.reference for item in self.components)
        if len(references) < 2 or len({item.casefold() for item in references}) != len(references):
            raise ValueError("Unconnected peer sources require unique component references")
        if references != tuple(sorted(references, key=str.casefold)):
            raise ValueError("Unconnected peer component references must be ordered")
        expected_pins = tuple(f"{reference}.{self.pin_number}" for reference in references)
        if tuple(item.pin for item in self.assignments) != expected_pins:
            raise ValueError("Unconnected peer assignments must cover the exact peer pins")
        if len({item.pin.casefold() for item in self.assignments}) != len(self.assignments):
            raise ValueError("Unconnected peer assignment pins must be unique")
        if not any(not item.nets for item in self.assignments) or not any(
            item.nets for item in self.assignments
        ):
            raise ValueError("Unconnected peer sources require both open and assigned pins")

        symbols = tuple(
            sorted(
                {item.symbol for item in self.components},
                key=lambda item: (item.casefold(), item),
            )
        )
        if self.peer_symbols != symbols:
            raise ValueError("Unconnected peer symbols must match component identities")
        if self.peer_identity_basis == "exact_symbol":
            if not peer_symbols_match_casefolded_identity(self.peer_identity, symbols):
                raise ValueError("Exact-symbol peer identity must match every component")
        elif any(
            item.part_id is None or item.part_id.strip().casefold() != self.peer_identity.casefold()
            for item in self.components
        ):
            raise ValueError("PART_ID peer identity must match every component")

        expected_types = {
            "power_output": frozenset({"power_out"}),
            "signal_output": frozenset({"output"}),
            "signal_input": frozenset({"input", "input_low"}),
            "bidirectional": frozenset({"bidirectional"}),
        }
        if self.electrical_type.casefold() not in expected_types[self.kind]:
            raise ValueError("Unconnected peer source must match its native electrical role")
        for anchor in self.shared_anchors:
            anchor_references = tuple(pin.rpartition(".")[0] for pin in anchor.pins)
            anchor_numbers = tuple(pin.rpartition(".")[2] for pin in anchor.pins)
            if (
                anchor_references != references
                or len({number.casefold() for number in anchor_numbers}) != 1
            ):
                raise ValueError("Unconnected peer anchors must cover the exact component group")
            if anchor_numbers[0].casefold() == self.pin_number.casefold():
                raise ValueError("Unconnected peer anchors must use a different pin number")
        if len({item.casefold() for item in self.outlier_pins}) != len(self.outlier_pins):
            raise ValueError("Unconnected peer outlier pins must be unique")
        if any(item not in expected_pins for item in self.outlier_pins):
            raise ValueError("Unconnected peer outlier pins must belong to the peer group")
        return self

    @property
    def rule_id(self) -> ComponentPeerPinRuleId:
        """Map the retained electrical role to its component-peer rule owner."""
        match self.kind:
            case "power_output":
                return "component.peer_power_output_unconnected"
            case "signal_output":
                return "component.peer_signal_output_unconnected"
            case "signal_input":
                return "component.peer_signal_input_unconnected"
            case "bidirectional":
                return "component.peer_bidirectional_pin_unconnected"
            case _ as unreachable:
                assert_never(unreachable)

    @property
    def shared_anchor_contacts(self) -> tuple[str, ...]:
        """Render the established anchor evidence from typed pins and nets."""
        return tuple(" / ".join(item.pins) + f" -> {item.net}" for item in self.shared_anchors)


class GenericPeerPinAssignmentOutlierSource(StrictModel):
    """Source facts needed to reconstruct a generic peer-pin review candidate."""

    peer_identity_basis: Literal["exact_symbol", "part_id"]
    peer_identity: NonEmptyText
    peer_symbols: tuple[NonEmptyText, ...]
    components: tuple[ComponentPeerPinIdentitySource, ...]
    pin_number: NonEmptyText
    pin_function: NonEmptyText | None
    electrical_type: NonEmptyText
    assignments: tuple[ComponentPeerPinAssignmentSource, ...]
    shared_anchors: tuple[ComponentPeerPinAnchorSource, ...]
    majority_net: NetName
    outlier_pins: tuple[Reference, ...]

    @model_validator(mode="after")
    def source_rows_match_peer_assignment(self) -> GenericPeerPinAssignmentOutlierSource:
        if len(self.components) < 3:
            raise ValueError("Generic peer assignment outliers require at least three peers")
        references = tuple(item.reference for item in self.components)
        if len({item.casefold() for item in references}) != len(references):
            raise ValueError("Generic peer assignment component references must be unique")
        if references != tuple(sorted(references, key=str.casefold)):
            raise ValueError("Generic peer assignment components must be ordered")
        if tuple(item.pin for item in self.assignments) != tuple(
            f"{reference}.{self.pin_number}" for reference in references
        ):
            raise ValueError("Generic peer assignments must cover the exact peer pins")
        if len({item.pin.casefold() for item in self.assignments}) != len(self.assignments):
            raise ValueError("Generic peer assignment pins must be unique")
        if self.peer_symbols != tuple(
            sorted(
                {item.symbol for item in self.components}, key=lambda item: (item.casefold(), item)
            )
        ):
            raise ValueError("Generic peer symbols must match the exact component identities")
        if self.peer_identity_basis == "exact_symbol":
            if not peer_symbols_match_casefolded_identity(self.peer_identity, self.peer_symbols):
                raise ValueError("Exact-symbol peer identity must match every component symbol")
        elif (
            len(self.peer_symbols) < 2
            or any(item.part_id is None or not item.part_id.strip() for item in self.components)
            or any(
                item.part_id.strip().casefold() != self.peer_identity.casefold()
                for item in self.components
                if item.part_id is not None
            )
        ):
            raise ValueError("PART_ID peer identity must match distinct native symbols")
        if self.peer_identity_basis == "part_id":
            values = {item.value.strip().casefold() for item in self.components}
            footprints = {item.footprint.strip().casefold() for item in self.components}
            if len(values) != 1 or "" in values or len(footprints) != 1 or "" in footprints:
                raise ValueError("PART_ID peer sources require matching value and footprint facts")

        assigned_nets = tuple(item.net for item in self.assignments)
        net_counts = {net: assigned_nets.count(net) for net in set(assigned_nets)}
        majority_count = net_counts.get(self.majority_net, 0)
        if majority_count < 2 or majority_count * 2 <= len(self.assignments):
            raise ValueError("Generic peer assignment source requires a strict majority")
        expected_outliers = tuple(
            item.pin for item in self.assignments if item.net != self.majority_net
        )
        if not expected_outliers or self.outlier_pins != expected_outliers:
            raise ValueError("Generic peer outlier pins must match the majority comparison")
        if not self.shared_anchors:
            raise ValueError("Generic peer assignment sources require a shared exact-net anchor")
        target_pin_key = self.pin_number.casefold()
        for anchor in self.shared_anchors:
            if tuple(pin.rpartition(".")[0] for pin in anchor.pins) != references:
                raise ValueError("Generic peer anchor pins must cover the exact peer components")
            anchor_numbers = tuple(pin.rpartition(".")[2] for pin in anchor.pins)
            if len({number.casefold() for number in anchor_numbers}) != 1:
                raise ValueError("Generic peer anchors must use one matching pin number")
            if anchor_numbers[0].casefold() == target_pin_key:
                raise ValueError("Generic peer anchors must use a different pin")
        return self

    @property
    def shared_anchor_contacts(self) -> tuple[str, ...]:
        """Render the stable legacy evidence from structured anchor facts."""
        return tuple(
            " / ".join(anchor.pins) + f" -> {anchor.net}" for anchor in self.shared_anchors
        )


class ComponentPeerPinRuleCoverage(StrictModel):
    """Source-bound applicability counts for one typed component-peer pin rule."""

    rule_id: ComponentPeerPinRuleId
    status: Literal[
        "NO_COMPARABLE_PEERS",
        "INCOMPLETE_COMPONENT_IDENTITY",
        "INCOMPLETE_PIN_INVENTORY",
        "NO_MATCHING_PIN_TYPES",
        "NO_COMPATIBLE_PIN_FUNCTIONS",
        "NO_UNAMBIGUOUS_ASSIGNMENTS",
        "NO_COMPLETE_ASSIGNMENTS",
        "PARTIALLY_EVALUATED",
        "EVALUATED",
    ]
    mode: Literal["review", "block", "off"]
    netlist_sha256: Digest
    exact_symbol_peer_group_count: NonNegativeCount
    part_id_peer_group_count: NonNegativeCount
    part_id_candidate_group_count: NonNegativeCount = 0
    part_id_incomplete_component_identity_group_count: NonNegativeCount = 0
    part_id_incomplete_component_identity_references: tuple[Reference, ...] = ()
    incomplete_pin_inventory_group_count: NonNegativeCount
    incomplete_pin_inventory_references: tuple[Reference, ...] = ()
    complete_pin_inventory_group_count: NonNegativeCount
    comparable_pin_group_count: NonNegativeCount
    matching_electrical_type_pin_group_count: NonNegativeCount
    compatible_function_pin_group_count: NonNegativeCount
    ambiguous_assignment_pin_group_count: NonNegativeCount
    unambiguous_assignment_pin_group_count: NonNegativeCount
    open_assignment_pin_group_count: NonNegativeCount = 0
    candidate_group_count: NonNegativeCount
    deduplicated_candidate_group_count: NonNegativeCount
    finding_count: NonNegativeCount
    suppressed_candidate_count: NonNegativeCount
    unconnected_pin_sources: tuple[ComponentPeerUnconnectedPinSource, ...] | None = None
    power_input_assignment_divergence_sources: (
        tuple[GenericPowerInputDivergenceSource, ...] | None
    ) = None
    generic_peer_pin_assignment_outlier_sources: (
        tuple[GenericPeerPinAssignmentOutlierSource, ...] | None
    ) = None
    named_power_input_sources: tuple[NamedPowerInputPeerSource, ...] | None = None
    generic_peer_pin_open_sources: peer_open_report_models.ComponentPeerOpenReportSourceRows = None

    @model_validator(mode="after")
    def coverage_counts_match_scope(self) -> ComponentPeerPinRuleCoverage:
        if self.unconnected_pin_sources is not None:
            if self.rule_id not in UNCONNECTED_PEER_PIN_RULE_IDS:
                raise ValueError("Unconnected peer sources belong to an unconnected-pin rule")
            if len(self.unconnected_pin_sources) != self.finding_count:
                raise ValueError("Unconnected peer sources must match the finding count")
            if any(item.rule_id != self.rule_id for item in self.unconnected_pin_sources):
                raise ValueError("Unconnected peer sources must match their coverage rule")
        if self.power_input_assignment_divergence_sources is not None:
            if self.rule_id != "component.peer_power_input_assignment_divergence":
                raise ValueError("Generic power-input sources belong to their matching rule")
            if len(self.power_input_assignment_divergence_sources) != self.finding_count:
                raise ValueError("Generic power-input source rows must match finding counts")
        if self.generic_peer_pin_assignment_outlier_sources is not None:
            if self.rule_id != "component.generic_peer_pin_assignment_outlier":
                raise ValueError("Generic peer assignment sources belong to their matching rule")
            if len(self.generic_peer_pin_assignment_outlier_sources) != self.candidate_group_count:
                raise ValueError("Generic peer source rows must match candidate group counts")
        if self.named_power_input_sources is not None:
            if self.rule_id not in NAMED_POWER_INPUT_RULE_IDS:
                raise ValueError("Named power-input sources belong to their matching rule")
            validate_named_power_input_source_rows(
                self.rule_id, self.named_power_input_sources, self.finding_count
            )
        peer_open_report_models.validate_optional_coverage_source_rows(
            self.rule_id, self.generic_peer_pin_open_sources, self.finding_count
        )
        if len(set(self.part_id_incomplete_component_identity_references)) != len(
            self.part_id_incomplete_component_identity_references
        ):
            raise ValueError("Incomplete component identity references must be unique")
        if (
            any(
                (
                    self.part_id_candidate_group_count,
                    self.part_id_incomplete_component_identity_group_count,
                    self.part_id_incomplete_component_identity_references,
                )
            )
            and self.part_id_peer_group_count
            + (self.part_id_incomplete_component_identity_group_count)
            != self.part_id_candidate_group_count
        ):
            raise ValueError("Component PART_ID candidates must have one identity outcome")
        if self.part_id_incomplete_component_identity_group_count > (
            self.part_id_candidate_group_count
        ):
            raise ValueError("Incomplete component identities cannot exceed PART_ID candidates")
        if (self.part_id_incomplete_component_identity_group_count == 0) != (
            len(self.part_id_incomplete_component_identity_references) == 0
        ):
            raise ValueError("Incomplete component identity counts must match their references")
        if len(set(self.incomplete_pin_inventory_references)) != len(
            self.incomplete_pin_inventory_references
        ):
            raise ValueError("Incomplete component peer inventory references must be unique")
        peer_group_count = self.exact_symbol_peer_group_count + self.part_id_peer_group_count
        if self.incomplete_pin_inventory_group_count > peer_group_count:
            raise ValueError("Incomplete peer inventories cannot exceed comparable peer groups")
        if self.complete_pin_inventory_group_count > peer_group_count:
            raise ValueError("Complete peer inventories cannot exceed comparable peer groups")
        if self.incomplete_pin_inventory_group_count + self.complete_pin_inventory_group_count != (
            peer_group_count
        ):
            raise ValueError("Peer component groups must have complete or incomplete inventories")
        if (self.incomplete_pin_inventory_group_count == 0) != (
            len(self.incomplete_pin_inventory_references) == 0
        ):
            raise ValueError("Incomplete peer inventory counts must match their references")
        if self.matching_electrical_type_pin_group_count > self.comparable_pin_group_count:
            raise ValueError("Matching peer pin types cannot exceed comparable pin groups")
        if self.compatible_function_pin_group_count > (
            self.matching_electrical_type_pin_group_count
        ):
            raise ValueError("Compatible peer pin functions require matching native pin types")
        if (
            self.ambiguous_assignment_pin_group_count
            + (self.unambiguous_assignment_pin_group_count)
            != self.compatible_function_pin_group_count
        ):
            raise ValueError("Compatible peer pin groups must have unambiguous or ambiguous nets")
        if self.open_assignment_pin_group_count > self.unambiguous_assignment_pin_group_count:
            raise ValueError("Open peer assignments require unambiguous assignments")
        if self.candidate_group_count > self.unambiguous_assignment_pin_group_count:
            raise ValueError("Peer-pin candidates require unambiguous assignments")
        if self.deduplicated_candidate_group_count > self.unambiguous_assignment_pin_group_count:
            raise ValueError("Deduplicated peer-pin candidates require unambiguous assignments")
        if self.finding_count + self.suppressed_candidate_count != self.candidate_group_count:
            raise ValueError("Peer-pin findings and suppressed candidates must balance")

        expected_status = (
            "INCOMPLETE_COMPONENT_IDENTITY"
            if peer_group_count == 0 and self.part_id_candidate_group_count > 0
            else "NO_COMPARABLE_PEERS"
            if peer_group_count == 0
            else "INCOMPLETE_PIN_INVENTORY"
            if self.complete_pin_inventory_group_count == 0
            else "NO_MATCHING_PIN_TYPES"
            if self.matching_electrical_type_pin_group_count == 0
            else "NO_COMPATIBLE_PIN_FUNCTIONS"
            if self.compatible_function_pin_group_count == 0
            else "NO_UNAMBIGUOUS_ASSIGNMENTS"
            if self.unambiguous_assignment_pin_group_count == 0
            else "NO_COMPLETE_ASSIGNMENTS"
            if (
                self.rule_id in POWER_INPUT_DIVERGENCE_RULE_IDS
                and self.open_assignment_pin_group_count
                == self.unambiguous_assignment_pin_group_count
            )
            else "PARTIALLY_EVALUATED"
            if (
                self.incomplete_pin_inventory_group_count > 0
                or self.part_id_incomplete_component_identity_group_count > 0
                or (
                    self.rule_id in POWER_INPUT_DIVERGENCE_RULE_IDS
                    and self.open_assignment_pin_group_count > 0
                )
            )
            else "EVALUATED"
        )
        if self.status != expected_status:
            raise ValueError("Component peer-pin coverage status does not match its counts")
        return self
