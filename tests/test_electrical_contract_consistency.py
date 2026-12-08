"""Keep authored grounding and pin-relationship contracts satisfiable together."""

from __future__ import annotations

from typing import Literal

import pytest
from pydantic import ValidationError

from kicad_tooling.hwrepo.analysis_state_models import AnalysisNotApplicable, AnalysisPending
from kicad_tooling.hwrepo.can_termination_models import CanTerminationAnalysis
from kicad_tooling.hwrepo.component_rating_models import (
    ComponentPowerRatingAnalysis,
    ComponentPowerRatingRequirement,
    ComponentVoltageRatingAnalysis,
    ComponentVoltageRatingRequirement,
)
from kicad_tooling.hwrepo.connector_contact_rating_models import ConnectorContactRatingAnalysis
from kicad_tooling.hwrepo.control_input_models import ControlInputsAnalysis
from kicad_tooling.hwrepo.electrical_analysis_contract_models import ElectricalAnalysisContract
from kicad_tooling.hwrepo.grounding_models import GroundDomain, GroundingAnalysis
from kicad_tooling.hwrepo.i2c_pullup_models import I2cPullupAnalysis
from kicad_tooling.hwrepo.mosfet_stress_models import MosfetStressAnalysis
from kicad_tooling.hwrepo.pin_connectivity_models import (
    PinConnectivityAnalysis,
    PinRelationshipRule,
)
from kicad_tooling.hwrepo.power_connectivity_models import PowerConnectivityAnalysis
from kicad_tooling.hwrepo.usb_c_models import UsbCAnalysis
from tests.electrical_power_connectivity_support import power_connectivity_requirement

pytestmark = [
    pytest.mark.design_lint,
    pytest.mark.evidence_lint,
    pytest.mark.connector_lint,
    pytest.mark.power_lint,
    pytest.mark.return_path_lint,
]

_Topology = Literal["common_net", "separate_nets", "assigned", "unconnected"]
_DomainSpec = tuple[str, tuple[str, ...]]


def _grounding(*domains: _DomainSpec) -> GroundingAnalysis:
    return GroundingAnalysis(
        basis="Synthetic authored grounding domains.",
        domains=tuple(GroundDomain(net=net, pins=pins) for net, pins in domains),
    )


def _rule(
    identifier: str,
    topology: _Topology,
    pins: tuple[str, ...],
    *,
    net: str | None = None,
) -> PinRelationshipRule:
    return PinRelationshipRule(
        id=identifier,
        basis=f"Synthetic authored basis for {identifier}.",
        topology=topology,
        pins=pins,
        net=net,
    )


def _pin_connectivity(*rules: PinRelationshipRule) -> PinConnectivityAnalysis:
    return PinConnectivityAnalysis(
        basis="Synthetic authored pin relationships.",
        rules=rules,
    )


def _voltage_requirement(
    reference: str,
    nets: tuple[str, str],
    *,
    identifier: str | None = None,
    pins: tuple[str, str] | None = None,
) -> ComponentVoltageRatingRequirement:
    return ComponentVoltageRatingRequirement(
        id=identifier or f"{reference.casefold()}-voltage",
        reference=reference,
        expected_symbol="Synthetic:TwoPinPart",
        expected_footprint="Synthetic:TwoPinFootprint",
        expected_part_id=f"SYN-{reference}",
        pins=pins or (f"{reference}.1", f"{reference}.2"),
        nets=nets,
        rated_working_voltage_v=50,
        maximum_expected_voltage_v=24,
        maximum_utilization_fraction=0.8,
        rating_source="Synthetic tooling fixture rating source",
        rating_conditions="Synthetic rated operating conditions",
        stress_basis="Synthetic project-authored voltage envelope",
    )


def _voltage_ratings(
    *requirements: ComponentVoltageRatingRequirement,
) -> ComponentVoltageRatingAnalysis:
    return ComponentVoltageRatingAnalysis(
        basis="Synthetic reviewed component voltage rating map.",
        requirements=requirements,
    )


def _power_requirement(
    reference: str,
    nets: tuple[str, str],
    *,
    identifier: str | None = None,
) -> ComponentPowerRatingRequirement:
    return ComponentPowerRatingRequirement(
        id=identifier or f"{reference.casefold()}-power",
        reference=reference,
        expected_symbol="Synthetic:TwoPinPart",
        expected_footprint="Synthetic:TwoPinFootprint",
        expected_part_id=f"SYN-{reference}",
        pins=(f"{reference}.1", f"{reference}.2"),
        nets=nets,
        rated_power_w=1,
        derated_allowable_power_w=0.8,
        maximum_expected_power_w=0.2,
        maximum_utilization_fraction=0.25,
        rating_source="Synthetic tooling fixture rating source",
        rating_conditions="Synthetic rated operating conditions",
        derating_basis="Synthetic project-authored thermal limit",
        stress_basis="Synthetic project-authored power envelope",
    )


def _power_ratings(
    *requirements: ComponentPowerRatingRequirement,
) -> ComponentPowerRatingAnalysis:
    return ComponentPowerRatingAnalysis(
        basis="Synthetic reviewed component power rating map.",
        requirements=requirements,
    )


def _contract(
    grounding: GroundingAnalysis | AnalysisNotApplicable | AnalysisPending,
    pin_connectivity: PinConnectivityAnalysis | AnalysisNotApplicable | AnalysisPending | None,
    power_connectivity: (
        PowerConnectivityAnalysis | AnalysisNotApplicable | AnalysisPending | None
    ) = None,
    component_voltage_ratings: (
        ComponentVoltageRatingAnalysis | AnalysisNotApplicable | AnalysisPending | None
    ) = None,
    component_power_ratings: (
        ComponentPowerRatingAnalysis | AnalysisNotApplicable | AnalysisPending | None
    ) = None,
    connector_contact_ratings: (
        ConnectorContactRatingAnalysis | AnalysisNotApplicable | AnalysisPending | None
    ) = None,
    mosfet_stress: MosfetStressAnalysis | AnalysisNotApplicable | AnalysisPending | None = None,
    i2c_pullups: I2cPullupAnalysis | AnalysisNotApplicable | AnalysisPending | None = None,
    control_inputs: ControlInputsAnalysis | AnalysisNotApplicable | AnalysisPending | None = None,
    can_termination: CanTerminationAnalysis | AnalysisNotApplicable | AnalysisPending | None = None,
    usb_c: UsbCAnalysis | AnalysisNotApplicable | AnalysisPending | None = None,
) -> ElectricalAnalysisContract:
    not_applicable = AnalysisNotApplicable(
        mode="not_applicable",
        reason="Not used by the synthetic consistency fixture.",
    )
    return ElectricalAnalysisContract(
        project_id="synthetic-contract-consistency",
        ngspice_version="not invoked in this fixture",
        grounding=grounding,
        pin_connectivity=pin_connectivity,
        power_connectivity=power_connectivity,
        component_voltage_ratings=component_voltage_ratings,
        component_power_ratings=component_power_ratings,
        connector_contact_ratings=connector_contact_ratings,
        mosfet_stress=mosfet_stress,
        i2c_pullups=i2c_pullups,
        control_inputs=control_inputs,
        can_termination=can_termination,
        usb_c=usb_c,
        power=not_applicable,
        high_frequency=not_applicable,
    )


@pytest.mark.parametrize(
    ("domains", "rule", "reason"),
    (
        (
            (("RETURN", ("J1.1", "J2.1")),),
            _rule("separate-returns", "separate_nets", ("J1.1", "J2.1")),
            "grounding assigns both to 'RETURN'",
        ),
        (
            (("RETURN", ("J1.1",)),),
            _rule("named-shield", "common_net", ("J1.1", "J2.1"), net="SHIELD"),
            "different exact grounding nets",
        ),
        (
            (("RETURN", ("J1.1",)), ("SHIELD", ("J2.1",))),
            _rule("common-return", "common_net", ("J1.1", "J2.1")),
            "different exact grounding nets",
        ),
        (
            (("RETURN", ("J1.1",)),),
            _rule("open-return", "unconnected", ("J1.1",)),
            "both grounded and required unconnected",
        ),
    ),
)
def test_cross_contract_contradictions_are_rejected(
    domains: tuple[_DomainSpec, ...],
    rule: PinRelationshipRule,
    reason: str,
) -> None:
    with pytest.raises(ValidationError) as error:
        _contract(_grounding(*domains), _pin_connectivity(rule))

    assert "Grounding and pin-connectivity requirements conflict" in str(error.value)
    assert rule.id in str(error.value)
    assert reason in str(error.value)


def test_compatible_cross_contract_requirements_are_accepted() -> None:
    contract = _contract(
        _grounding(
            ("RETURN", ("J1.1", "J2.1")),
            ("SHIELD", ("J3.1",)),
            ("SIGNAL", ("J4.1",)),
        ),
        _pin_connectivity(
            _rule("same-return", "common_net", ("j1.1", "J2.1"), net="RETURN"),
            _rule("distinct-domains", "separate_nets", ("J1.1", "J3.1")),
            _rule("assigned-return", "assigned", ("J2.1",)),
            _rule("open-reserved", "unconnected", ("J9.1",)),
        ),
    )

    assert isinstance(contract.grounding, GroundingAnalysis)
    assert isinstance(contract.pin_connectivity, PinConnectivityAnalysis)


def test_pending_grounding_does_not_invent_a_cross_contract_conflict() -> None:
    contract = _contract(
        AnalysisPending(reason="Synthetic grounding review is not complete."),
        _pin_connectivity(_rule("open-reserved", "unconnected", ("J1.1",))),
        power_connectivity_requirement(),
    )

    assert isinstance(contract.grounding, AnalysisPending)


@pytest.mark.parametrize(
    "rule",
    (
        _rule("open-load", "unconnected", ("U40.1",)),
        _rule("split-loads", "separate_nets", ("U40.1", "U41.1")),
        _rule("wrong-load-rail", "common_net", ("U40.1", "U41.1"), net="OTHER"),
        _rule("wrong-input-rail", "common_net", ("J40.1", "J41.1"), net="OTHER"),
    ),
)
def test_power_endpoint_relationship_contradictions_are_rejected(
    rule: PinRelationshipRule,
) -> None:
    with pytest.raises(ValidationError) as error:
        _contract(
            _grounding(("UNUSED", ("J99.1",))),
            _pin_connectivity(rule),
            power_connectivity_requirement(),
        )

    assert "Power-connectivity and pin-connectivity requirements conflict" in str(error.value)
    assert rule.id in str(error.value)


def test_any_source_group_is_valid_when_one_endpoint_satisfies_pin_rules() -> None:
    contract = _contract(
        _grounding(("UNUSED", ("J99.1",))),
        _pin_connectivity(_rule("unused-alternative", "unconnected", ("J40.1",))),
        power_connectivity_requirement(source_selection="any"),
    )

    assert isinstance(contract.power_connectivity, PowerConnectivityAnalysis)


def test_any_source_group_is_rejected_when_all_alternatives_are_impossible() -> None:
    with pytest.raises(ValidationError) as error:
        _contract(
            _grounding(("UNUSED", ("J99.1",))),
            _pin_connectivity(
                _rule("open-first", "unconnected", ("J40.1",)),
                _rule("open-second", "unconnected", ("J41.1",)),
            ),
            power_connectivity_requirement(source_selection="any"),
        )

    assert "every alternative endpoint conflicts" in str(error.value)
    assert "'barrel-input' conflicts with pin rule 'open-first'" in str(error.value)
    assert "'terminal-input' conflicts with pin rule 'open-second'" in str(error.value)


def test_matching_exact_power_relationships_and_pending_power_are_accepted() -> None:
    compatible = _contract(
        _grounding(("UNUSED", ("J99.1",))),
        _pin_connectivity(_rule("same-load-rail", "common_net", ("U40.1", "U41.1"), net="VIN_IN")),
        power_connectivity_requirement(),
    )
    pending = _contract(
        _grounding(("UNUSED", ("J99.1",))),
        _pin_connectivity(_rule("open-unmapped", "unconnected", ("J9.1",))),
        AnalysisPending(reason="Synthetic power map is not ready."),
    )

    assert isinstance(compatible.power_connectivity, PowerConnectivityAnalysis)
    assert isinstance(pending.power_connectivity, AnalysisPending)


@pytest.mark.parametrize("pin", ("U40.1", "J40.1"))
def test_grounding_and_mandatory_power_endpoints_cannot_assign_different_nets(
    pin: str,
) -> None:
    with pytest.raises(ValidationError) as error:
        _contract(
            _grounding(("RETURN", (pin,))),
            None,
            power_connectivity_requirement(),
        )

    message = str(error.value)
    assert "Grounding and power-connectivity requirements conflict" in message
    assert pin in message
    assert "'RETURN'" in message
    assert "'VIN_IN'" in message


def test_grounding_and_power_maps_accept_the_same_exact_net() -> None:
    contract = _contract(
        _grounding(("VIN_IN", ("U40.1", "J40.1"))),
        None,
        power_connectivity_requirement(),
    )

    assert isinstance(contract.grounding, GroundingAnalysis)


def test_any_power_source_group_keeps_an_ungrounded_alternative_viable() -> None:
    contract = _contract(
        _grounding(("RETURN", ("J40.1",))),
        None,
        power_connectivity_requirement(source_selection="any"),
    )

    assert isinstance(contract.power_connectivity, PowerConnectivityAnalysis)


def test_any_power_source_group_reports_all_grounded_conflicts() -> None:
    with pytest.raises(ValidationError) as error:
        _contract(
            _grounding(("RETURN", ("J40.1",)), ("SHIELD", ("J41.1",))),
            None,
            power_connectivity_requirement(source_selection="any"),
        )

    message = str(error.value)
    assert "every alternative endpoint conflicts" in message
    assert "'barrel-input': J40.1 is grounded on 'RETURN'" in message
    assert "'terminal-input': J41.1 is grounded on 'SHIELD'" in message
