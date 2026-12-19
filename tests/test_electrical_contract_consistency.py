"""Keep authored pin/net maps and relationship contracts consistent."""

from __future__ import annotations

import pytest
from pydantic import ValidationError

from kicad_tooling.hwrepo.analysis_state_models import AnalysisNotApplicable, AnalysisPending
from kicad_tooling.hwrepo.component_rating_models import ComponentVoltageRatingAnalysis
from kicad_tooling.hwrepo.grounding_models import GroundingAnalysis
from kicad_tooling.hwrepo.pcb_test_access_models import (
    ExcludedTestAccess,
    RequiredTestAccess,
)
from kicad_tooling.hwrepo.pcb_test_access_models import (
    TestAccessAnalysis as AccessAnalysis,
)
from kicad_tooling.hwrepo.pcb_test_access_models import (
    TestAccessEndpointRequirement as AccessEndpointRequirement,
)
from kicad_tooling.hwrepo.pin_connectivity_models import (
    PinConnectivityAnalysis,
    PinRelationshipRule,
)
from kicad_tooling.hwrepo.power_connectivity_models import PowerConnectivityAnalysis
from tests.electrical_contract_consistency_support import (
    DomainSpec,
    component_voltage_ratings,
    component_voltage_requirement,
    electrical_analysis_contract,
    grounding_requirement,
    pin_connectivity_requirement,
    pin_relationship_rule,
)
from tests.electrical_power_connectivity_support import power_connectivity_requirement

pytestmark = [
    pytest.mark.design_lint,
    pytest.mark.evidence_lint,
    pytest.mark.connector_lint,
    pytest.mark.power_lint,
    pytest.mark.return_path_lint,
]


@pytest.mark.parametrize(
    ("domains", "rule", "reason"),
    (
        (
            (("RETURN", ("J1.1", "J2.1")),),
            pin_relationship_rule("separate-returns", "separate_nets", ("J1.1", "J2.1")),
            "grounding assigns both to 'RETURN'",
        ),
        (
            (("RETURN", ("J1.1",)),),
            pin_relationship_rule("named-shield", "common_net", ("J1.1", "J2.1"), net="SHIELD"),
            "different exact grounding nets",
        ),
        (
            (("RETURN", ("J1.1",)), ("SHIELD", ("J2.1",))),
            pin_relationship_rule("common-return", "common_net", ("J1.1", "J2.1")),
            "different exact grounding nets",
        ),
        (
            (("RETURN", ("J1.1",)),),
            pin_relationship_rule("open-return", "unconnected", ("J1.1",)),
            "both grounded and required unconnected",
        ),
    ),
)
def test_cross_contract_contradictions_are_rejected(
    domains: tuple[DomainSpec, ...],
    rule: PinRelationshipRule,
    reason: str,
) -> None:
    with pytest.raises(ValidationError) as error:
        electrical_analysis_contract(
            grounding_requirement(*domains), pin_connectivity_requirement(rule)
        )

    assert "Grounding and pin-connectivity requirements conflict" in str(error.value)
    assert rule.id in str(error.value)
    assert reason in str(error.value)


def test_compatible_cross_contract_requirements_are_accepted() -> None:
    contract = electrical_analysis_contract(
        grounding_requirement(
            ("RETURN", ("J1.1", "J2.1")),
            ("SHIELD", ("J3.1",)),
            ("SIGNAL", ("J4.1",)),
        ),
        pin_connectivity_requirement(
            pin_relationship_rule("same-return", "common_net", ("j1.1", "J2.1"), net="RETURN"),
            pin_relationship_rule("distinct-domains", "separate_nets", ("J1.1", "J3.1")),
            pin_relationship_rule("assigned-return", "assigned", ("J2.1",)),
            pin_relationship_rule("open-reserved", "unconnected", ("J9.1",)),
        ),
    )

    assert isinstance(contract.grounding, GroundingAnalysis)
    assert isinstance(contract.pin_connectivity, PinConnectivityAnalysis)


@pytest.mark.parametrize(
    ("rule", "reason"),
    (
        (
            pin_relationship_rule("reserved-open", "unconnected", ("U50.1",)),
            "required unconnected",
        ),
        (
            pin_relationship_rule("split-rail", "common_net", ("U50.1", "U50.2")),
            "different exact nets",
        ),
    ),
)
def test_exact_pin_net_maps_cannot_contradict_pin_relationship_rules(
    rule: PinRelationshipRule, reason: str
) -> None:
    with pytest.raises(ValidationError) as error:
        electrical_analysis_contract(
            grounding_requirement(("UNUSED", ("J99.1",))),
            pin_connectivity_requirement(rule),
            component_voltage_ratings=component_voltage_ratings(
                component_voltage_requirement("U50", ("SUPPLY", "RETURN"))
            ),
        )

    assert "Exact pin/net and pin-connectivity requirements conflict" in str(error.value)
    assert rule.id in str(error.value)
    assert reason in str(error.value)


def test_compatible_exact_pin_net_map_and_relationship_rules_are_accepted() -> None:
    contract = electrical_analysis_contract(
        grounding_requirement(("UNUSED", ("J99.1",))),
        pin_connectivity_requirement(
            pin_relationship_rule("separate-rails", "separate_nets", ("U50.1", "U50.2")),
            pin_relationship_rule("unrelated-open", "unconnected", ("J50.1",)),
        ),
        component_voltage_ratings=component_voltage_ratings(
            component_voltage_requirement("U50", ("SUPPLY", "RETURN"))
        ),
    )

    assert isinstance(contract.component_voltage_ratings, ComponentVoltageRatingAnalysis)


def test_pending_exact_pin_net_map_does_not_conflict_with_pin_rules() -> None:
    contract = electrical_analysis_contract(
        grounding_requirement(("UNUSED", ("J99.1",))),
        pin_connectivity_requirement(
            pin_relationship_rule("reserved-open", "unconnected", ("U50.1",))
        ),
        component_voltage_ratings=AnalysisPending(
            reason="Synthetic component rating mapping is not complete."
        ),
    )

    assert isinstance(contract.component_voltage_ratings, AnalysisPending)


def test_pending_grounding_does_not_invent_a_cross_contract_conflict() -> None:
    contract = electrical_analysis_contract(
        AnalysisPending(reason="Synthetic grounding review is not complete."),
        pin_connectivity_requirement(
            pin_relationship_rule("open-reserved", "unconnected", ("J1.1",))
        ),
        power_connectivity_requirement(),
    )

    assert isinstance(contract.grounding, AnalysisPending)


@pytest.mark.parametrize(
    "rule",
    (
        pin_relationship_rule("open-load", "unconnected", ("U40.1",)),
        pin_relationship_rule("split-loads", "separate_nets", ("U40.1", "U41.1")),
        pin_relationship_rule("wrong-load-rail", "common_net", ("U40.1", "U41.1"), net="OTHER"),
        pin_relationship_rule("wrong-input-rail", "common_net", ("J40.1", "J41.1"), net="OTHER"),
    ),
)
def test_power_endpoint_relationship_contradictions_are_rejected(
    rule: PinRelationshipRule,
) -> None:
    with pytest.raises(ValidationError) as error:
        electrical_analysis_contract(
            grounding_requirement(("UNUSED", ("J99.1",))),
            pin_connectivity_requirement(rule),
            power_connectivity_requirement(),
        )

    assert "Power-connectivity and pin-connectivity requirements conflict" in str(error.value)
    assert rule.id in str(error.value)


def test_any_source_group_is_valid_when_one_endpoint_satisfies_pin_rules() -> None:
    contract = electrical_analysis_contract(
        grounding_requirement(("UNUSED", ("J99.1",))),
        pin_connectivity_requirement(
            pin_relationship_rule("unused-alternative", "unconnected", ("J40.1",))
        ),
        power_connectivity_requirement(source_selection="any"),
    )

    assert isinstance(contract.power_connectivity, PowerConnectivityAnalysis)


def test_any_source_group_is_rejected_when_all_alternatives_are_impossible() -> None:
    with pytest.raises(ValidationError) as error:
        electrical_analysis_contract(
            grounding_requirement(("UNUSED", ("J99.1",))),
            pin_connectivity_requirement(
                pin_relationship_rule("open-first", "unconnected", ("J40.1",)),
                pin_relationship_rule("open-second", "unconnected", ("J41.1",)),
            ),
            power_connectivity_requirement(source_selection="any"),
        )

    assert "every alternative endpoint conflicts" in str(error.value)
    assert "'barrel-input' conflicts with pin rule 'open-first'" in str(error.value)
    assert "'terminal-input' conflicts with pin rule 'open-second'" in str(error.value)


def test_matching_exact_power_relationships_and_pending_power_are_accepted() -> None:
    compatible = electrical_analysis_contract(
        grounding_requirement(("UNUSED", ("J99.1",))),
        pin_connectivity_requirement(
            pin_relationship_rule("same-load-rail", "common_net", ("U40.1", "U41.1"), net="VIN_IN")
        ),
        power_connectivity_requirement(),
    )
    pending = electrical_analysis_contract(
        grounding_requirement(("UNUSED", ("J99.1",))),
        pin_connectivity_requirement(
            pin_relationship_rule("open-unmapped", "unconnected", ("J9.1",))
        ),
        AnalysisPending(reason="Synthetic power map is not ready."),
    )

    assert isinstance(compatible.power_connectivity, PowerConnectivityAnalysis)
    assert isinstance(pending.power_connectivity, AnalysisPending)


@pytest.mark.parametrize("pin", ("U40.1", "J40.1"))
def test_grounding_and_mandatory_power_endpoints_cannot_assign_different_nets(
    pin: str,
) -> None:
    with pytest.raises(ValidationError) as error:
        electrical_analysis_contract(
            grounding_requirement(("RETURN", (pin,))),
            None,
            power_connectivity_requirement(),
        )

    message = str(error.value)
    assert "Grounding and power-connectivity requirements conflict" in message
    assert pin in message
    assert "'RETURN'" in message
    assert "'VIN_IN'" in message


def test_grounding_and_power_maps_accept_the_same_exact_net() -> None:
    contract = electrical_analysis_contract(
        grounding_requirement(("VIN_IN", ("U40.1", "J40.1"))),
        None,
        power_connectivity_requirement(),
    )

    assert isinstance(contract.grounding, GroundingAnalysis)


def test_any_power_source_group_keeps_an_ungrounded_alternative_viable() -> None:
    contract = electrical_analysis_contract(
        grounding_requirement(("RETURN", ("J40.1",))),
        None,
        power_connectivity_requirement(source_selection="any"),
    )

    assert isinstance(contract.power_connectivity, PowerConnectivityAnalysis)


def test_any_power_source_group_reports_all_grounded_conflicts() -> None:
    with pytest.raises(ValidationError) as error:
        electrical_analysis_contract(
            grounding_requirement(("RETURN", ("J40.1",)), ("SHIELD", ("J41.1",))),
            None,
            power_connectivity_requirement(source_selection="any"),
        )

    message = str(error.value)
    assert "every alternative endpoint conflicts" in message
    assert "'barrel-input': J40.1 is grounded on 'RETURN'" in message
    assert "'terminal-input': J41.1 is grounded on 'SHIELD'" in message


def _test_access_requirement(pin: str, net: str) -> AccessAnalysis:
    reference = pin.rsplit(".", 1)[0]
    return AccessAnalysis(
        basis="Synthetic authored test-access requirements.",
        decisions=(
            RequiredTestAccess(
                mode="required",
                id="access",
                basis="Synthetic access point.",
                net=net,
                endpoints=(
                    AccessEndpointRequirement(
                        kind="programming_connector",
                        reference=reference,
                        symbol="Synthetic:PowerRegulator"
                        if reference == "U40"
                        else "Synthetic:Connector",
                        footprint="Package_SO:SOIC-8"
                        if reference == "U40"
                        else "Synthetic:Connector_Footprint",
                        pin=pin,
                        electrical_type="passive",
                    ),
                ),
            ),
        ),
        pcb_accessibility=AnalysisPending(reason="Synthetic PCB access review is pending."),
    )


def test_test_access_net_conflicting_with_grounding_is_rejected() -> None:
    with pytest.raises(ValidationError) as error:
        electrical_analysis_contract(
            grounding_requirement(("CHASSIS", ("J1.1",))),
            None,
            test_access=_test_access_requirement("J1.1", "USB_RETURN"),
        )

    message = str(error.value)
    assert "Exact pin/net and grounding requirements conflict" in message
    assert "test-access decision 'access'" in message
    assert "'USB_RETURN'" in message
    assert "'CHASSIS'" in message


def test_test_access_net_matching_grounding_is_accepted() -> None:
    contract = electrical_analysis_contract(
        grounding_requirement(("USB_RETURN", ("J1.1",))),
        None,
        test_access=_test_access_requirement("J1.1", "USB_RETURN"),
    )

    assert isinstance(contract.test_access, AccessAnalysis)


def test_test_access_net_conflicting_with_power_endpoint_is_rejected() -> None:
    with pytest.raises(ValidationError) as error:
        electrical_analysis_contract(
            grounding_requirement(("UNUSED", ("J99.1",))),
            None,
            power_connectivity_requirement(),
            test_access=_test_access_requirement("U40.1", "RETURN"),
        )

    message = str(error.value)
    assert "Exact pin/net and power-connectivity requirements conflict" in message
    assert "U40.1" in message
    assert "'RETURN'" in message
    assert "'VIN_IN'" in message


def test_test_access_net_matching_power_endpoint_is_accepted() -> None:
    contract = electrical_analysis_contract(
        grounding_requirement(("UNUSED", ("J99.1",))),
        None,
        power_connectivity_requirement(),
        test_access=_test_access_requirement("U40.1", "VIN_IN"),
    )

    assert isinstance(contract.test_access, AccessAnalysis)


def test_test_access_endpoint_conflicting_with_pin_relationship_is_rejected() -> None:
    with pytest.raises(ValidationError) as error:
        electrical_analysis_contract(
            grounding_requirement(("UNUSED", ("J99.1",))),
            pin_connectivity_requirement(
                pin_relationship_rule("reserved-open", "unconnected", ("J1.1",))
            ),
            test_access=_test_access_requirement("J1.1", "USB_RETURN"),
        )

    message = str(error.value)
    assert "Exact pin/net and pin-connectivity requirements conflict" in message
    assert "reserved-open" in message
    assert "required unconnected" in message


def test_test_access_net_matching_pin_relationship_is_accepted() -> None:
    contract = electrical_analysis_contract(
        grounding_requirement(("UNUSED", ("J99.1",))),
        pin_connectivity_requirement(
            pin_relationship_rule("common-return", "common_net", ("J1.1", "J2.1"), net="USB_RETURN")
        ),
        test_access=_test_access_requirement("J1.1", "USB_RETURN"),
    )

    assert isinstance(contract.pin_connectivity, PinConnectivityAnalysis)


@pytest.mark.parametrize(
    "state",
    (
        AnalysisPending(reason="Synthetic test-access map is pending."),
        AnalysisNotApplicable(
            mode="not_applicable", reason="Synthetic test access is not applicable."
        ),
        AccessAnalysis(
            basis="Synthetic reviewed test-access scope.",
            decisions=(
                ExcludedTestAccess(
                    mode="not_required",
                    id="no-access",
                    basis="Synthetic reviewed decision.",
                    net="JTAG_TMS",
                    reason="No test access is required for this net.",
                ),
            ),
            pcb_accessibility=AnalysisPending(reason="No access surface is in scope."),
        ),
    ),
)
def test_inactive_test_access_scope_does_not_invent_assignments(
    state: AccessAnalysis | AnalysisPending | AnalysisNotApplicable,
) -> None:
    contract = electrical_analysis_contract(
        grounding_requirement(("CHASSIS", ("J1.1",))),
        None,
        test_access=state,
    )

    assert contract.test_access is state
