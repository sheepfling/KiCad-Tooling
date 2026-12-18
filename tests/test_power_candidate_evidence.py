"""Power candidate projections preserve their typed scan source and wire fields."""

from __future__ import annotations

from collections.abc import MutableMapping
from dataclasses import replace
from operator import setitem
from typing import cast

import pytest

from kicad_tooling.hwrepo.design_lint import candidates
from kicad_tooling.hwrepo.design_lint_ic_decoupling_candidate_evidence import (
    IcDecouplingFindingEvidence,
)
from kicad_tooling.hwrepo.design_lint_power_candidate_evidence import (
    NumberedPowerRailEvidence,
    PowerCandidate,
    PowerCandidateSource,
    project_power_candidate_evidence,
)
from kicad_tooling.hwrepo.design_lint_power_decoupling import ic_decoupling_candidates
from kicad_tooling.hwrepo.design_lint_power_pin_role_evidence import (
    NamedPowerPinNetRoleConflictEvidence,
    NamedSupplyPinNegativeRailEvidence,
)
from kicad_tooling.hwrepo.design_lint_power_regulator_passives import (
    regulator_required_passive_candidates,
)
from kicad_tooling.hwrepo.design_lint_regulator_passive_candidate_evidence import (
    RegulatorPassiveTopologyFindingEvidence,
)
from kicad_tooling.hwrepo.netlist_contract_models import NetlistContract
from kicad_tooling.hwrepo.power_rail_models import NumberedPowerRailGroup
from kicad_tooling.hwrepo.power_rails import numbered_power_rail_groups
from tests.design_lint_fixtures.ic_decoupling import ic_decoupling_map, ic_decoupling_netlist
from tests.design_lint_fixtures.power_pin_net_roles import (
    positive_supply_on_return_netlist,
    supply_pin_on_rail_netlist,
)
from tests.test_regulator_feedback import regulator_netlist
from tests.test_regulator_required_passives import topology_map

pytestmark = [pytest.mark.design_lint, pytest.mark.power_lint]


def _numbered_power_rail_source() -> NumberedPowerRailEvidence:
    observed = NetlistContract(
        components={},
        nets={"5V_1": ("J1.1",), "5V_2": ("J2.1",)},
    )
    (group,) = numbered_power_rail_groups(observed)
    return NumberedPowerRailEvidence(observed=observed, group=group)


@pytest.mark.parametrize(
    ("source", "rule_id", "evidence"),
    [
        pytest.param(
            _numbered_power_rail_source(),
            "net.numbered_power_rails",
            {"5V_1": ("J1.1",), "5V_2": ("J2.1",)},
            id="numbered-rails",
        ),
        pytest.param(
            NamedPowerPinNetRoleConflictEvidence(
                observed=positive_supply_on_return_netlist(),
                pin="U1.1",
                function="VDD",
                net="GND",
                opposite_role_sources=("net_name=return_like",),
            ),
            "power.pin_function_net_role_conflict",
            {
                "U1.1": ("native_function=VDD", "pin_role=positive_supply:vdd"),
                "assigned_net": ("GND",),
                "opposite_net_role_sources": ("net_name=return_like",),
            },
            id="power-pin-role-conflict",
        ),
        pytest.param(
            NamedSupplyPinNegativeRailEvidence(
                observed=supply_pin_on_rail_netlist("-5V"),
                pin="U1.1",
                function="VDD",
                net="-5V",
            ),
            "power.named_supply_pin_on_negative_rail",
            {
                "U1.1": ("native_function=VDD", "supply_function_key=vdd"),
                "assigned_net": ("-5V",),
                "negative_rail_key": ("5V",),
            },
            id="named-negative-rail",
        ),
    ],
)
def test_power_projection_keeps_report_fields_bound_to_typed_source(
    source: PowerCandidateSource,
    rule_id: str,
    evidence: dict[str, tuple[str, ...]],
) -> None:
    projection = project_power_candidate_evidence(source)
    candidate = PowerCandidate.from_source_evidence(source, subject="review", message="inspect")

    assert projection.rule_id == rule_id
    assert dict(projection.evidence) == evidence
    assert candidate.source_evidence is source
    assert candidate.rule_id == rule_id
    assert dict(candidate.evidence) == evidence


def test_power_candidate_rejects_fields_that_do_not_match_its_source() -> None:
    from kicad_tooling.hwrepo.power_decoupling import ic_power_rails_without_fitted_capacitors
    from kicad_tooling.hwrepo.power_decoupling_evidence import PowerDecouplingEvidence
    from tests.design_lint_fixtures.power_input_paths import source_path_netlist

    observed = source_path_netlist(capacitor_present=False)
    (gap,) = ic_power_rails_without_fitted_capacitors(observed)
    source = PowerDecouplingEvidence(observed, gap)

    with pytest.raises(ValueError, match="typed source projection"):
        PowerCandidate(
            rule_id="power.ic_rail_without_fitted_capacitor",
            subject="review",
            message="inspect",
            evidence={"net": ("OTHER",)},
            source_evidence=source,
        )


def test_numbered_rail_source_copies_and_freezes_its_net_mapping() -> None:
    input_map = {"5V_1": ("J1.1",)}
    source = NumberedPowerRailGroup(stem="5V", nets=input_map)
    input_map["5V_1"] = ("J2.1",)

    assert source.nets == {"5V_1": ("J1.1",)}
    assert source.model_dump_json() == '{"stem":"5V","nets":{"5V_1":["J1.1"]}}'
    with pytest.raises(TypeError):
        setitem(cast(MutableMapping[str, tuple[str, ...]], source.nets), "5V_2", ("J2.1",))


def test_numbered_power_rail_evidence_rejects_a_group_from_another_netlist() -> None:
    source = _numbered_power_rail_source()
    changed_source = source.observed.model_copy(
        update={"nets": {"5V_1": ("J1.1",), "5V_2": ("J3.1",)}}
    )

    with pytest.raises(ValueError, match="current netlist"):
        NumberedPowerRailEvidence(observed=changed_source, group=source.group)


def test_numbered_power_rail_projection_revalidates_the_retained_source() -> None:
    source = _numbered_power_rail_source()
    changed_source = source.observed.model_copy(
        update={"nets": {"5V_1": ("J1.1",), "5V_2": ("J3.1",)}}
    )
    object.__setattr__(source, "observed", changed_source)

    with pytest.raises(ValueError, match="current netlist"):
        project_power_candidate_evidence(source)


def test_power_pin_role_sources_reject_stale_assignments() -> None:
    role_source = NamedPowerPinNetRoleConflictEvidence(
        observed=positive_supply_on_return_netlist(),
        pin="U1.1",
        function="VDD",
        net="GND",
        opposite_role_sources=("net_name=return_like",),
    )
    negative_rail_source = NamedSupplyPinNegativeRailEvidence(
        observed=supply_pin_on_rail_netlist("-5V"),
        pin="U1.1",
        function="VDD",
        net="-5V",
    )

    with pytest.raises(ValueError, match="exact current net assignment"):
        NamedPowerPinNetRoleConflictEvidence(
            observed=role_source.observed,
            pin=role_source.pin,
            function=role_source.function,
            net="+5V",
            opposite_role_sources=role_source.opposite_role_sources,
        )
    with pytest.raises(ValueError, match="exact current net assignment"):
        NamedSupplyPinNegativeRailEvidence(
            observed=negative_rail_source.observed,
            pin=negative_rail_source.pin,
            function=negative_rail_source.function,
            net="-3V3",
        )


def test_ic_decoupling_candidate_revalidates_its_authored_map_and_netlist() -> None:
    observed = ic_decoupling_netlist(("47nF",))
    requirements = ic_decoupling_map()
    (candidate,) = ic_decoupling_candidates(observed, requirements)

    assert isinstance(candidate, PowerCandidate)
    assert isinstance(candidate.source_evidence, IcDecouplingFindingEvidence)
    assert candidate.evidence["capacitor_values_pf"] == ("C1=47000",)
    assert candidate.evidence["observed_total_capacitance_pf"] == ("47000",)
    assert candidate.evidence["mapping_issues"] == ()
    assert candidate.evidence["requirement_sha256"] == (
        candidate.source_evidence.requirement_sha256,
    )

    with pytest.raises(ValueError, match="current netlist and map"):
        replace(
            candidate.source_evidence,
            observed=ic_decoupling_netlist(("100nF",)),
        )
    with pytest.raises(ValueError, match="authored requirement"):
        replace(
            candidate.source_evidence,
            requirements=ic_decoupling_map(minimum_total_pf=80_000.0),
        )


def test_regulator_passive_candidate_revalidates_its_authored_map_and_netlist() -> None:
    observed = regulator_netlist()
    requirements = topology_map()
    (candidate,) = regulator_required_passive_candidates(observed, requirements)

    assert isinstance(candidate, PowerCandidate)
    assert isinstance(candidate.source_evidence, RegulatorPassiveTopologyFindingEvidence)
    assert candidate.evidence["topology_id"] == ("main-regulator",)
    assert candidate.evidence["issues"] == candidate.source_evidence.issues
    assert candidate.evidence["map_sha256"] == (candidate.source_evidence.map_sha256,)

    with pytest.raises(ValueError, match="one current topology mismatch"):
        replace(
            candidate.source_evidence,
            observed=regulator_netlist(with_compensation_capacitor=True),
        )
    with pytest.raises(ValueError, match="current map and netlist"):
        replace(candidate.source_evidence, requirements=topology_map(include_alternative=True))


def test_power_source_path_candidate_revalidates_native_source() -> None:
    from kicad_tooling.hwrepo.power_source_path_evidence import PowerSourcePathEvidence
    from tests.design_lint_fixtures.power_input_paths import source_path_netlist

    observed = source_path_netlist(wrong_rail=True)
    (candidate,) = [
        item
        for item in candidates(observed)
        if item.rule_id == "power.input_without_supported_source_path"
    ]
    assert isinstance(candidate, PowerCandidate)
    assert isinstance(candidate.source_evidence, PowerSourcePathEvidence)
    with pytest.raises(ValueError, match="current native netlist"):
        replace(candidate.source_evidence, observed=source_path_netlist())
    with pytest.raises(ValueError, match="current native netlist"):
        replace(
            candidate.source_evidence,
            covered_input_pins=frozenset(candidate.source_evidence.gap.input_pins),
        )


def test_power_decoupling_candidate_revalidates_native_source() -> None:
    from kicad_tooling.hwrepo.power_decoupling_evidence import PowerDecouplingEvidence
    from tests.design_lint_fixtures.power_input_paths import source_path_netlist

    observed = source_path_netlist(capacitor_present=False)
    (candidate,) = [
        item
        for item in candidates(observed)
        if item.rule_id == "power.ic_rail_without_fitted_capacitor"
    ]
    assert isinstance(candidate, PowerCandidate)
    assert isinstance(candidate.source_evidence, PowerDecouplingEvidence)
    with pytest.raises(ValueError, match="current native netlist"):
        replace(candidate.source_evidence, observed=source_path_netlist())


def test_split_supply_candidate_revalidates_native_source() -> None:
    from kicad_tooling.hwrepo.power_input_domain_evidence import PowerInputDomainEvidence
    from tests.design_lint_fixtures.same_voltage_power_inputs import (
        same_voltage_power_input_netlist,
    )

    source = same_voltage_power_input_netlist()
    (candidate,) = [
        item
        for item in candidates(source)
        if item.rule_id == "component.same_voltage_power_inputs_split"
    ]
    assert isinstance(candidate, PowerCandidate)
    assert isinstance(candidate.source_evidence, PowerInputDomainEvidence)
    with pytest.raises(ValueError, match="current native netlist"):
        replace(candidate.source_evidence, observed=source.model_copy(update={"nets": {}}))


def test_repeated_supply_candidate_revalidates_native_source() -> None:
    from kicad_tooling.hwrepo.repeated_supply_evidence import RepeatedSupplyEvidence
    from tests.design_lint_fixtures import repeated_component_supply_pins

    observed = repeated_component_supply_pins()
    (candidate,) = [
        item
        for item in candidates(observed)
        if item.rule_id == "component.repeated_supply_pin_function"
    ]
    assert isinstance(candidate, PowerCandidate)
    assert isinstance(candidate.source_evidence, RepeatedSupplyEvidence)
    with pytest.raises(ValueError, match="current native netlist"):
        replace(
            candidate.source_evidence,
            observed=repeated_component_supply_pins(second_pin_assigned=False),
        )


def test_connector_capacitor_candidate_revalidates_native_source() -> None:
    from kicad_tooling.hwrepo.connector_capacitor_evidence import ConnectorCapacitorEvidence
    from tests.design_lint_fixtures import connector_capacitor_only_netlist

    observed = connector_capacitor_only_netlist()
    (candidate,) = [
        item
        for item in candidates(observed)
        if item.rule_id == "net.connector_capacitor_only_no_dc_anchor"
    ]
    assert isinstance(candidate, PowerCandidate)
    assert isinstance(candidate.source_evidence, ConnectorCapacitorEvidence)
    with pytest.raises(ValueError, match="current native netlist"):
        replace(candidate.source_evidence, observed=connector_capacitor_only_netlist(dnp=("C1",)))


@pytest.mark.parametrize("kind", ("role", "negative", "output"))
def test_power_pin_projection_revalidates_retained_native_source(kind: str) -> None:
    from kicad_tooling.hwrepo.design_lint_power_pin_role_evidence import (
        ReturnLikeNetPowerOutputEvidence,
    )
    from tests.design_lint_fixtures.power_pin_net_roles import return_like_power_output_netlist

    source: PowerCandidateSource
    if kind == "role":
        source = NamedPowerPinNetRoleConflictEvidence(
            observed=positive_supply_on_return_netlist(),
            pin="U1.1",
            function="VDD",
            net="GND",
            opposite_role_sources=("net_name=return_like",),
        )
    elif kind == "negative":
        source = NamedSupplyPinNegativeRailEvidence(
            observed=supply_pin_on_rail_netlist("-5V"),
            pin="U1.1",
            function="VDD",
            net="-5V",
        )
    else:
        source = ReturnLikeNetPowerOutputEvidence(
            observed=return_like_power_output_netlist(), net="VSS", source_pins=("U1.1",)
        )
    changed = source.observed.model_copy(update={"nets": {"OTHER": ("U1.1",)}})
    object.__setattr__(source, "observed", changed)
    with pytest.raises(ValueError):
        project_power_candidate_evidence(source)


def test_ic_decoupling_projection_revalidates_retained_source() -> None:
    (candidate,) = ic_decoupling_candidates(ic_decoupling_netlist(("47nF",)), ic_decoupling_map())
    assert isinstance(candidate, PowerCandidate)
    source = candidate.source_evidence
    assert isinstance(source, IcDecouplingFindingEvidence)
    object.__setattr__(source, "observed", ic_decoupling_netlist(("100nF",)))
    with pytest.raises(ValueError, match="current netlist and map"):
        project_power_candidate_evidence(source)


def test_regulator_projection_revalidates_retained_source() -> None:
    observed = regulator_netlist()
    requirements = topology_map()
    mismatches = regulator_required_passive_candidates(observed, requirements)
    assert mismatches
    candidate = mismatches[0]
    assert isinstance(candidate, PowerCandidate)
    source = candidate.source_evidence
    assert isinstance(source, RegulatorPassiveTopologyFindingEvidence)
    object.__setattr__(source, "issues", ("stale issue",))
    with pytest.raises(ValueError, match="current map and netlist"):
        project_power_candidate_evidence(source)
