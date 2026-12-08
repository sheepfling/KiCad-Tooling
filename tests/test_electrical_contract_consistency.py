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

pytestmark = [
    pytest.mark.design_lint,
    pytest.mark.evidence_lint,
    pytest.mark.connector_lint,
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
    )

    assert isinstance(contract.grounding, AnalysisPending)
