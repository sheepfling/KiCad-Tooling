"""Typed source projections for schematic power and supply candidate findings."""

from __future__ import annotations

from collections.abc import Mapping
from dataclasses import dataclass
from typing import TypeAlias

from .connector_capacitor_evidence import ConnectorCapacitorEvidence
from .design_lint_ic_decoupling_candidate_evidence import IcDecouplingFindingEvidence
from .design_lint_power_pin_role_evidence import (
    NamedPowerPinNetRoleConflictEvidence,
    NamedSupplyPinNegativeRailEvidence,
    ReturnLikeNetPowerOutputEvidence,
)
from .design_lint_regulator_passive_candidate_evidence import (
    RegulatorPassiveTopologyFindingEvidence,
)
from .design_lint_rule_types import DesignLintRuleId
from .design_lint_types import Candidate, CandidateEvidenceProjection
from .netlist_contract_models import NetlistContract
from .power_decoupling_evidence import PowerDecouplingEvidence
from .power_input_domain_evidence import PowerInputDomainEvidence
from .power_rail_models import NumberedPowerRailGroup
from .power_rails import numbered_power_rail_groups
from .power_source_path_evidence import PowerSourcePathEvidence
from .repeated_supply_evidence import RepeatedSupplyEvidence


@dataclass(frozen=True, slots=True)
class NumberedPowerRailEvidence:
    """A numbered-rail review group replayable against its native netlist."""

    observed: NetlistContract
    group: NumberedPowerRailGroup

    def __post_init__(self) -> None:
        self.validate_current_source()

    def validate_current_source(self) -> None:
        """Require the retained group to match the current normalized netlist."""
        observed: object = getattr(self, "observed", None)
        group: object = getattr(self, "group", None)
        if not isinstance(observed, NetlistContract) or not isinstance(
            group, NumberedPowerRailGroup
        ):
            raise TypeError("Numbered power-rail evidence requires a netlist and rail group")
        if group not in numbered_power_rail_groups(observed):
            raise ValueError(
                "Numbered power-rail evidence must match a group in the current netlist"
            )


PowerCandidateSource: TypeAlias = (
    PowerInputDomainEvidence
    | PowerDecouplingEvidence
    | PowerSourcePathEvidence
    | ConnectorCapacitorEvidence
    | RepeatedSupplyEvidence
    | NumberedPowerRailEvidence
    | NamedPowerPinNetRoleConflictEvidence
    | NamedSupplyPinNegativeRailEvidence
    | ReturnLikeNetPowerOutputEvidence
    | IcDecouplingFindingEvidence
    | RegulatorPassiveTopologyFindingEvidence
)

_SAME_VOLTAGE_POWER_INPUTS: DesignLintRuleId = "component.same_voltage_power_inputs_split"
_IC_RAIL_CAPACITOR_GAP: DesignLintRuleId = "power.ic_rail_without_fitted_capacitor"
_POWER_INPUT_SOURCE_PATH_GAP: DesignLintRuleId = "power.input_without_supported_source_path"
_CONNECTOR_CAPACITOR_ONLY_NET: DesignLintRuleId = "net.connector_capacitor_only_no_dc_anchor"
_REPEATED_SUPPLY_PIN_FUNCTION: DesignLintRuleId = "component.repeated_supply_pin_function"
_NUMBERED_POWER_RAILS: DesignLintRuleId = "net.numbered_power_rails"
_POWER_PIN_NET_ROLE_CONFLICT: DesignLintRuleId = "power.pin_function_net_role_conflict"
_NAMED_SUPPLY_PIN_ON_NEGATIVE_RAIL: DesignLintRuleId = "power.named_supply_pin_on_negative_rail"
_RETURN_LIKE_NET_POWER_OUTPUT: DesignLintRuleId = "power.return_like_net_has_native_power_output"
_IC_DECOUPLING_BELOW_MINIMUM: DesignLintRuleId = "power.ic_decoupling_below_project_minimum"
_REGULATOR_PASSIVE_TOPOLOGY_MISMATCH: DesignLintRuleId = (
    "power.regulator_required_passive_topology_mismatch"
)


def _string_tuples(values: Mapping[str, tuple[str, ...]]) -> dict[str, tuple[str, ...]]:
    """Project typed net and pin maps into the report's stable string fields."""
    return {str(key): tuple(str(value) for value in items) for key, items in values.items()}


def project_power_candidate_evidence(
    source: PowerCandidateSource,
) -> CandidateEvidenceProjection:
    """Map a typed power scan record to its established rule and evidence fields."""
    if isinstance(source, PowerInputDomainEvidence):
        source.validate_current_source()
        return CandidateEvidenceProjection(
            rule_id=_SAME_VOLTAGE_POWER_INPUTS,
            evidence=_string_tuples(source.split.pins),
        )
    if isinstance(source, PowerDecouplingEvidence):
        source.validate_current_source()
        gap = source.gap
        evidence = {
            "net": (gap.net,),
            "power_input_pins": gap.input_pins,
            "component_references": gap.component_references,
        }
        return CandidateEvidenceProjection(rule_id=_IC_RAIL_CAPACITOR_GAP, evidence=evidence)
    if isinstance(source, PowerSourcePathEvidence):
        source.validate_current_source()
        gap = source.gap
        anchor_state = "recognized" if gap.source_nets else "not_recognized"
        evidence = {
            "net": (gap.net,),
            "power_input_pins": gap.input_pins,
            "fitted_capacitors_to_return": gap.capacitor_references,
            "recognized_source_nets": gap.source_nets,
            "source_anchor_state": (anchor_state,),
        }
        if gap.review_basis == "exact_vref_supply_label":
            evidence["review_basis"] = (gap.review_basis,)
        return CandidateEvidenceProjection(rule_id=_POWER_INPUT_SOURCE_PATH_GAP, evidence=evidence)
    if isinstance(source, ConnectorCapacitorEvidence):
        source.validate_current_source()
        finding = source.finding
        evidence = {
            "net": (finding.net,),
            "connector_pins": finding.connector_pins,
            "capacitor_pins": finding.capacitor_pins,
            "component_symbols": finding.component_symbols,
        }
        return CandidateEvidenceProjection(rule_id=_CONNECTOR_CAPACITOR_ONLY_NET, evidence=evidence)
    if isinstance(source, RepeatedSupplyEvidence):
        source.validate_current_source()
        return CandidateEvidenceProjection(
            rule_id=_REPEATED_SUPPLY_PIN_FUNCTION,
            evidence=_string_tuples(source.split.pins),
        )
    if isinstance(source, NamedPowerPinNetRoleConflictEvidence):
        source.validate_current_source()
        return CandidateEvidenceProjection(
            rule_id=_POWER_PIN_NET_ROLE_CONFLICT,
            evidence={
                source.pin: (
                    f"native_function={source.function}",
                    f"pin_role={source.pin_role}",
                ),
                "assigned_net": (source.net,),
                "opposite_net_role_sources": source.opposite_role_sources,
            },
        )
    if isinstance(source, NamedSupplyPinNegativeRailEvidence):
        source.validate_current_source()
        return CandidateEvidenceProjection(
            rule_id=_NAMED_SUPPLY_PIN_ON_NEGATIVE_RAIL,
            evidence={
                source.pin: (
                    f"native_function={source.function}",
                    f"supply_function_key={source.supply_function_key}",
                ),
                "assigned_net": (source.net,),
                "negative_rail_key": (source.negative_rail_key,),
            },
        )
    if isinstance(source, ReturnLikeNetPowerOutputEvidence):
        source.validate_current_source()
        return CandidateEvidenceProjection(
            rule_id=_RETURN_LIKE_NET_POWER_OUTPUT,
            evidence={
                **{pin: ("native_electrical_type=power_out",) for pin in source.source_pins},
                "assigned_net": (source.net,),
                "net_label_role": ("return_like",),
            },
        )
    if isinstance(source, IcDecouplingFindingEvidence):
        source.validate_current_source()
        requirement = source.requirement
        evidence = {
            "requirement_id": (requirement.id,),
            "basis": (requirement.basis,),
            "ic_reference": (requirement.ic_reference,),
            "power_pin": (requirement.power_pin,),
            "power_net": (requirement.power_net,),
            "return_net": (requirement.return_net,),
            "capacitor_references": tuple(item.reference for item in requirement.capacitors),
            "capacitor_values_pf": tuple(
                f"{item.reference}="
                f"{item.capacitance_pf if item.capacitance_pf is not None else 'unsupported'}"
                for item in source.review.capacitor_values
            ),
            "minimum_total_capacitance_pf": (str(source.minimum_pf),),
            "observed_total_capacitance_pf": (
                () if source.total_pf is None else (str(source.total_pf),)
            ),
            "requirement_sha256": (source.requirement_sha256,),
            "mapping_issues": source.review.issues,
        }
        if any(item.retained_fraction != 1 for item in source.review.capacitor_values):
            evidence["retained_capacitance_fractions"] = tuple(
                f"{item.reference}={item.retained_fraction}"
                for item in source.review.capacitor_values
            )
            evidence["effective_total_capacitance_pf"] = evidence.pop(
                "observed_total_capacitance_pf"
            )
        for cap in requirement.capacitors:
            if cap.voltage_envelope is not None:
                envelope = cap.voltage_envelope
                evidence[f"voltage_envelope_{cap.reference}"] = (
                    f"rating_v={envelope.rated_working_voltage_v}",
                    f"stress_v={envelope.maximum_expected_voltage_v}",
                    f"maximum_utilization={envelope.maximum_utilization_fraction}",
                    f"rating_basis={envelope.rating_basis}",
                    f"stress_basis={envelope.stress_basis}",
                )
            bounds = cap.capacitance_bounds
            if bounds is not None:
                key = f"capacitance_bounds_{cap.reference}"
                evidence[key] = (
                    f"tolerance={bounds.tolerance_fraction}",
                    f"bias={bounds.bias_fraction}",
                    f"temperature={bounds.temperature_fraction}",
                    f"basis={bounds.basis}",
                )
        return CandidateEvidenceProjection(rule_id=_IC_DECOUPLING_BELOW_MINIMUM, evidence=evidence)
    if isinstance(source, RegulatorPassiveTopologyFindingEvidence):
        source.validate_current_source()
        requirement = source.requirement
        evidence = {
            "topology_id": (requirement.id,),
            "regulator": (requirement.regulator.reference,),
            "required_passive_roles": tuple(
                f"{item.role}:{item.component.reference}" for item in requirement.required_passives
            ),
            "approved_alternatives": tuple(
                f"{alternative.id}:{alternative.basis}"
                for alternative in requirement.approved_alternatives
            ),
            "components": source.component_references,
            "issues": source.issues,
            "map_sha256": (source.map_sha256,),
        }
        return CandidateEvidenceProjection(
            rule_id=_REGULATOR_PASSIVE_TOPOLOGY_MISMATCH,
            evidence=evidence,
        )
    source.validate_current_source()
    return CandidateEvidenceProjection(
        rule_id=_NUMBERED_POWER_RAILS,
        evidence=_string_tuples(source.group.nets),
    )


@dataclass(frozen=True, slots=True)
class PowerCandidate(Candidate):
    """Power finding that retains the source record behind its report fields."""

    source_evidence: PowerCandidateSource

    @classmethod
    def from_source_evidence(
        cls,
        source_evidence: PowerCandidateSource,
        *,
        subject: str,
        message: str,
    ) -> PowerCandidate:
        projection = project_power_candidate_evidence(source_evidence)
        return cls(
            rule_id=projection.rule_id,
            subject=subject,
            message=message,
            evidence=projection.evidence,
            source_evidence=source_evidence,
        )

    def __post_init__(self) -> None:
        Candidate.__post_init__(self)
        projection = project_power_candidate_evidence(self.source_evidence)
        if self.rule_id != projection.rule_id or self.evidence != projection.evidence:
            raise ValueError("Power candidate fields must match their typed source projection")
