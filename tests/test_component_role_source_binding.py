"""Source identity and immutability for authored component-role resolutions."""

from __future__ import annotations

from collections.abc import MutableMapping
from dataclasses import replace
from operator import setitem
from typing import cast

import pytest

from kicad_tooling.hwrepo.component_roles import (
    ComponentRoleResolution,
    component_role_map_sha256,
    resolve_component_role_map,
)
from kicad_tooling.hwrepo.contract_coach_models import ContractCoachReport
from kicad_tooling.hwrepo.design_lint_component_coverage import ComponentMapCoverageInputs
from kicad_tooling.hwrepo.design_lint_evaluation_preparation import prepare_evaluation
from kicad_tooling.hwrepo.design_lint_evaluation_types import DesignLintEvaluationRequest
from kicad_tooling.hwrepo.design_lint_policy_models import DesignLintPolicy
from kicad_tooling.hwrepo.electrical_contract_source_binding import (
    ElectricalContractSourceIdentity,
)
from kicad_tooling.hwrepo.netlist_contract_models import ComponentContract, NetlistContract
from tests.design_lint_candidate_inputs_support import candidate_inputs
from tests.design_lint_fixtures.component_roles import custom_motor_role_map

pytestmark = [pytest.mark.design_lint, pytest.mark.component_lint, pytest.mark.architecture]

_NETLIST_SHA256 = "a" * 64


def _observed() -> NetlistContract:
    return NetlistContract(
        components={
            "M1": ComponentContract(
                value="Synthetic brushed motor",
                footprint="Training:Motor_2pin",
                part_id="training-motor",
            )
        },
        nets={"MOTOR": ("M1.1", "M1.2")},
        component_symbols={"M1": "Training:Motor_DC"},
        component_pin_numbers={"M1": ("1", "2")},
        pin_functions={"M1.1": "A", "M1.2": "B"},
        pin_electrical_types={"M1.1": "passive", "M1.2": "passive"},
    )


def _attempt_write(mapping: object) -> None:
    setitem(cast(MutableMapping[str, object], mapping), "m1", object())


def test_component_role_resolution_freezes_index_and_retains_both_sources() -> None:
    observed = _observed()
    role_map = custom_motor_role_map()
    resolution = resolve_component_role_map(
        observed,
        role_map,
        netlist_sha256=_NETLIST_SHA256,
    )

    assert resolution.observed is observed
    assert resolution.netlist_sha256 == _NETLIST_SHA256
    assert resolution.role_map_sha256 == component_role_map_sha256(role_map)
    assert resolution.by_reference["m1"] == role_map.entries[0]
    with pytest.raises(TypeError):
        _attempt_write(resolution.by_reference)


def test_component_role_resolution_rejects_changed_map_or_native_source() -> None:
    observed = _observed()
    role_map = custom_motor_role_map()
    resolution = resolve_component_role_map(
        observed,
        role_map,
        netlist_sha256=_NETLIST_SHA256,
    )

    with pytest.raises(ValueError, match="current authored role map"):
        resolution.require_source(observed, custom_motor_role_map("Changed basis"), _NETLIST_SHA256)
    with pytest.raises(ValueError, match="candidate netlist source"):
        resolution.require_source(observed, role_map, "b" * 64)
    changed_netlist = observed.model_copy(update={"nets": {"OTHER": ("M1.1", "M1.2")}})
    with pytest.raises(ValueError, match="observed netlist"):
        resolution.require_source(changed_netlist, role_map, _NETLIST_SHA256)


def test_component_role_resolution_rejects_missing_observed_source() -> None:
    observed = _observed()
    role_map = custom_motor_role_map()
    unbound = ComponentRoleResolution(
        by_reference={},
        issues=(),
        role_map_sha256=component_role_map_sha256(role_map),
        netlist_sha256=_NETLIST_SHA256,
    )

    with pytest.raises(ValueError, match="retain its observed netlist"):
        unbound.require_source(observed, role_map, _NETLIST_SHA256)


def test_prepared_evaluation_revalidates_component_role_sources() -> None:
    observed = _observed()
    role_map = custom_motor_role_map()
    policy = DesignLintPolicy(component_role_map=role_map)
    coach = ContractCoachReport(
        status="READY_FOR_REVIEW",
        project_id="synthetic-component-roles",
        observed=observed,
        netlist_sha256=_NETLIST_SHA256,
    )
    result = prepare_evaluation(
        DesignLintEvaluationRequest(
            project_id=coach.project_id,
            coach=coach,
            policy=policy,
            component_map_coverage=ComponentMapCoverageInputs(),
        )
    )

    assert result.prepared is not None
    prepared = result.prepared
    assert prepared.component_role_resolution.role_map_sha256 == component_role_map_sha256(role_map)
    stale = replace(prepared.component_role_resolution, role_map_sha256="c" * 64)
    with pytest.raises(ValueError, match="current authored role map"):
        replace(prepared, component_role_resolution=stale)


def test_prepared_candidate_inputs_match_the_evaluation_source_and_role_map() -> None:
    observed = _observed()
    role_map = custom_motor_role_map()
    policy = DesignLintPolicy(component_role_map=role_map)
    coach = ContractCoachReport(
        status="READY_FOR_REVIEW",
        project_id="synthetic-component-roles",
        observed=observed,
        netlist_sha256=_NETLIST_SHA256,
    )
    result = prepare_evaluation(
        DesignLintEvaluationRequest(
            project_id=coach.project_id,
            coach=coach,
            policy=policy,
            component_map_coverage=ComponentMapCoverageInputs(),
        )
    )

    assert result.prepared is not None
    prepared = result.prepared
    stale_observed = observed.model_copy(update={"nets": {"OTHER": ("M1.1", "M1.2")}})
    stale_netlist = candidate_inputs(stale_observed, netlist_sha256="b" * 64)
    stale_netlist = replace(stale_netlist, catalog=prepared.rule_modes.catalog)
    with pytest.raises(ValueError, match="request's observed native netlist"):
        replace(prepared, candidate_inputs=stale_netlist)

    stale_digest = candidate_inputs(observed, netlist_sha256="b" * 64)
    stale_digest = replace(stale_digest, catalog=prepared.rule_modes.catalog)
    with pytest.raises(ValueError, match="request's netlist digest"):
        replace(prepared, candidate_inputs=stale_digest)

    stale_identity = ElectricalContractSourceIdentity(
        path="contracts/electrical.json",
        sha256="c" * 64,
    )
    stale_contract = replace(
        prepared.candidate_inputs,
        control=replace(
            prepared.candidate_inputs.control,
            electrical_contract_source_identity=stale_identity,
        ),
        bus=replace(
            prepared.candidate_inputs.bus,
            i2c_pullup=replace(
                prepared.candidate_inputs.bus.i2c_pullup,
                electrical_contract_source_identity=stale_identity,
            ),
        ),
        electrical_contract_source_identity=stale_identity,
    )
    with pytest.raises(ValueError, match="request's electrical-contract identity"):
        replace(prepared, candidate_inputs=stale_contract)

    stale_role_map = replace(
        prepared.candidate_inputs,
        power=replace(prepared.candidate_inputs.power, component_role_map=None),
    )
    with pytest.raises(ValueError, match="current component-role map"):
        replace(prepared, candidate_inputs=stale_role_map)


def test_unconfigured_role_resolution_still_retains_netlist_identity() -> None:
    observed = _observed()
    resolution: ComponentRoleResolution = resolve_component_role_map(
        observed,
        None,
        netlist_sha256=_NETLIST_SHA256,
    )

    assert resolution.by_reference == {}
    assert resolution.role_map_sha256 is None
    resolution.require_source(observed, None, _NETLIST_SHA256)
