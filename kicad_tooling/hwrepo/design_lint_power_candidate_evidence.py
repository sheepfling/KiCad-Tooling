"""Typed source projections for schematic power and supply candidate findings."""

from __future__ import annotations

from collections.abc import Mapping
from dataclasses import dataclass
from typing import TypeAlias

from kicad_tooling.hwrepo.component_pin_patterns import RepeatedComponentSupplyPins
from kicad_tooling.hwrepo.component_power_input_domains import SplitPowerInputDomains
from kicad_tooling.hwrepo.design_lint_ic_decoupling_candidate_evidence import (
    IcDecouplingFindingEvidence,
)
from kicad_tooling.hwrepo.design_lint_power_pin_role_evidence import (
    NamedPowerPinNetRoleConflictEvidence,
    NamedSupplyPinNegativeRailEvidence,
)
from kicad_tooling.hwrepo.design_lint_regulator_passive_candidate_evidence import (
    RegulatorPassiveTopologyFindingEvidence,
)
from kicad_tooling.hwrepo.net_dc_reference import ConnectorCapacitorOnlyNet
from kicad_tooling.hwrepo.power_decoupling import PowerRailCapacitorGap
from kicad_tooling.hwrepo.power_pin_paths import PowerInputSourcePathGap
from kicad_tooling.hwrepo.power_rail_models import NumberedPowerRailGroup
from kicad_tooling.hwrepo.power_series_capacitor_balance import SeriesCapacitorBalanceReview

from .design_lint_rule_types import DesignLintRuleId
from .design_lint_types import Candidate, CandidateEvidenceProjection

PowerCandidateSource: TypeAlias = (
    SplitPowerInputDomains
    | PowerRailCapacitorGap
    | PowerInputSourcePathGap
    | ConnectorCapacitorOnlyNet
    | RepeatedComponentSupplyPins
    | NumberedPowerRailGroup
    | NamedPowerPinNetRoleConflictEvidence
    | NamedSupplyPinNegativeRailEvidence
    | IcDecouplingFindingEvidence
    | RegulatorPassiveTopologyFindingEvidence
    | SeriesCapacitorBalanceReview
)

_SAME_VOLTAGE_POWER_INPUTS: DesignLintRuleId = "component.same_voltage_power_inputs_split"
_IC_RAIL_CAPACITOR_GAP: DesignLintRuleId = "power.ic_rail_without_fitted_capacitor"
_POWER_INPUT_SOURCE_PATH_GAP: DesignLintRuleId = "power.input_without_supported_source_path"
_CONNECTOR_CAPACITOR_ONLY_NET: DesignLintRuleId = "net.connector_capacitor_only_no_dc_anchor"
_REPEATED_SUPPLY_PIN_FUNCTION: DesignLintRuleId = "component.repeated_supply_pin_function"
_NUMBERED_POWER_RAILS: DesignLintRuleId = "net.numbered_power_rails"
_POWER_PIN_NET_ROLE_CONFLICT: DesignLintRuleId = "power.pin_function_net_role_conflict"
_NAMED_SUPPLY_PIN_ON_NEGATIVE_RAIL: DesignLintRuleId = "power.named_supply_pin_on_negative_rail"
_IC_DECOUPLING_BELOW_MINIMUM: DesignLintRuleId = "power.ic_decoupling_below_project_minimum"
_REGULATOR_PASSIVE_TOPOLOGY_MISMATCH: DesignLintRuleId = (
    "power.regulator_required_passive_topology_mismatch"
)
_SERIES_CAPACITOR_BALANCE_REVIEW: DesignLintRuleId = "power.series_capacitor_balance_review"


def _string_tuples(values: Mapping[str, tuple[str, ...]]) -> dict[str, tuple[str, ...]]:
    """Project typed net and pin maps into the report's stable string fields."""
    return {str(key): tuple(str(value) for value in items) for key, items in values.items()}


def project_power_candidate_evidence(
    source: PowerCandidateSource,
) -> CandidateEvidenceProjection:
    """Map a typed power scan record to its established rule and evidence fields."""
    if isinstance(source, SplitPowerInputDomains):
        evidence = _string_tuples(source.pins)
        if source.pin_functions and source.function_keys:
            evidence = {
                **evidence,
                "native_pin_functions": tuple(
                    f"{pin}={source.pin_functions[pin]}" for pin in source.pins
                ),
                "recognized_power_function_keys": tuple(
                    f"{pin}={source.function_keys[pin]}" for pin in source.pins
                ),
            }
        return CandidateEvidenceProjection(
            rule_id=_SAME_VOLTAGE_POWER_INPUTS,
            evidence=evidence,
        )
    if isinstance(source, PowerRailCapacitorGap):
        evidence = {
            "net": (source.net,),
            "power_input_pins": source.input_pins,
            "component_references": source.component_references,
        }
        return CandidateEvidenceProjection(rule_id=_IC_RAIL_CAPACITOR_GAP, evidence=evidence)
    if isinstance(source, PowerInputSourcePathGap):
        anchor_state = "recognized" if source.source_nets else "not_recognized"
        evidence = {
            "net": (source.net,),
            "power_input_pins": source.input_pins,
            "fitted_capacitors_to_return": source.capacitor_references,
            "recognized_source_nets": source.source_nets,
            "source_anchor_state": (anchor_state,),
        }
        return CandidateEvidenceProjection(rule_id=_POWER_INPUT_SOURCE_PATH_GAP, evidence=evidence)
    if isinstance(source, ConnectorCapacitorOnlyNet):
        evidence = {
            "net": (source.net,),
            "connector_pins": source.connector_pins,
            "capacitor_pins": source.capacitor_pins,
            "component_symbols": source.component_symbols,
        }
        return CandidateEvidenceProjection(rule_id=_CONNECTOR_CAPACITOR_ONLY_NET, evidence=evidence)
    if isinstance(source, RepeatedComponentSupplyPins):
        return CandidateEvidenceProjection(
            rule_id=_REPEATED_SUPPLY_PIN_FUNCTION,
            evidence=_string_tuples(source.pins),
        )
    if isinstance(source, NamedPowerPinNetRoleConflictEvidence):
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
    if isinstance(source, IcDecouplingFindingEvidence):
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
        return CandidateEvidenceProjection(rule_id=_IC_DECOUPLING_BELOW_MINIMUM, evidence=evidence)
    if isinstance(source, RegulatorPassiveTopologyFindingEvidence):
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
    if isinstance(source, SeriesCapacitorBalanceReview):
        return CandidateEvidenceProjection(
            rule_id=_SERIES_CAPACITOR_BALANCE_REVIEW,
            evidence={
                "series_cells": tuple(
                    f"{cell.reference}={cell.capacitance_pf}pF" for cell in source.cells
                ),
                "series_nets": source.stack_nets,
                "cells_without_visible_shunts": source.cells_without_visible_shunts,
                "visible_shunts_by_cell": tuple(
                    f"{reference}={','.join(resistors) if resistors else '<none>'}"
                    for reference, resistors in source.shunts_by_cell
                ),
                "minimum_capacitance_pf": ("100000000000",),
            },
        )
    return CandidateEvidenceProjection(
        rule_id=_NUMBERED_POWER_RAILS,
        evidence=_string_tuples(source.nets),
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


def same_voltage_power_input_candidate(source: SplitPowerInputDomains) -> PowerCandidate:
    """Build the stable review candidate from a complete native supply split."""
    return PowerCandidate.from_source_evidence(
        source,
        subject=(
            f"{source.reference} ({source.symbol}): distinct supply inputs on separate "
            f"{source.nominal_voltage} V-labeled nets"
        ),
        message=(
            "Distinct native power-input functions on this fitted IC are assigned to separate "
            "net labels with the same explicit nominal-voltage clue. Review whether the split "
            "is intentional, such as filtering or a separate supply domain. The labels do not "
            "establish actual voltage or require the nets to be joined."
        ),
    )
