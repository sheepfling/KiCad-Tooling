"""Keep authored grounding and pin-relationship contracts satisfiable together."""

from __future__ import annotations

from typing import Literal

import pytest
from pydantic import ValidationError

from kicad_tooling.hwrepo.analysis_state_models import AnalysisNotApplicable, AnalysisPending
from kicad_tooling.hwrepo.electrical_analysis_contract_models import ElectricalAnalysisContract
from kicad_tooling.hwrepo.grounding_models import GroundDomain, GroundingAnalysis
from kicad_tooling.hwrepo.pin_connectivity_models import (
    PinConnectivityAnalysis,
    PinRelationshipRule,
)
from kicad_tooling.hwrepo.power_connectivity_models import PowerConnectivityAnalysis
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


def _contract(
    grounding: GroundingAnalysis | AnalysisNotApplicable | AnalysisPending,
    pin_connectivity: PinConnectivityAnalysis | AnalysisNotApplicable | AnalysisPending | None,
    power_connectivity: PowerConnectivityAnalysis | AnalysisPending | None = None,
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
