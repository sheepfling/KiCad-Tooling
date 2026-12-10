"""Power source/load connectivity contract regressions."""

from __future__ import annotations

import json
from pathlib import Path
from typing import Literal

import pytest

from kicad_tooling.hwrepo import electrical_netlist_contract_replay
from kicad_tooling.hwrepo.analysis_state_models import AnalysisNotApplicable
from kicad_tooling.hwrepo.models import (
    ElectricalAnalysisContract,
    ElectricalCheck,
    PowerAnalysis,
    PowerLoad,
    PowerRail,
    SimulationMeasure,
    TransientAnalysis,
)
from kicad_tooling.hwrepo.power_connectivity import power_connectivity_checks
from kicad_tooling.hwrepo.power_connectivity_coverage import (
    power_connectivity_connector_supply_coverage_check,
)
from kicad_tooling.hwrepo.power_connectivity_models import (
    PowerConnectivityAnalysis,
    PowerConnectivityRailRequirement,
    PowerLoadConnectivityRequirement,
)
from kicad_tooling.hwrepo.project_models import ProjectConfig
from tests.electrical_power_connectivity_support import (
    connector_supply_coverage,
    power_connectivity_netlist,
    power_connectivity_requirement,
)

pytestmark = [pytest.mark.design_lint, pytest.mark.power_lint]

PowerConnectivityFault = Literal[
    "source-wrong-net",
    "load-wrong-net",
    "source-dnp",
    "all-sources-dnp",
    "source-identity-wrong",
]


def _checks(
    requirement: PowerConnectivityAnalysis,
    fault: PowerConnectivityFault | None = None,
) -> dict[str, ElectricalCheck]:
    return {
        item.id: item
        for item in power_connectivity_checks(
            requirement,
            power_connectivity_netlist(fault=fault),
        )
    }


def _contract_with_power_map(
    power_connectivity: PowerConnectivityAnalysis,
) -> ElectricalAnalysisContract:
    """Build a minimal in-memory budget for the map-identity contract test."""
    digest = "0" * 64

    def transient_case(case_id: str, measures: tuple[SimulationMeasure, ...]) -> TransientAnalysis:
        return TransientAnalysis(
            id=case_id,
            basis="Synthetic model-bound power case",
            deck="synthetic/power.cir",
            model_sha256={"synthetic/power.cir": digest},
            source_sha256={"synthetic/design.kicad_sch": digest},
            step_s=0.001,
            stop_s=0.01,
            measures=measures,
        )

    return ElectricalAnalysisContract(
        project_id="synthetic-power-map",
        ngspice_version="47",
        grounding=AnalysisNotApplicable(mode="not_applicable", reason="Synthetic contract scope"),
        power=PowerAnalysis(
            rails=(
                PowerRail(
                    id="supply",
                    basis="Synthetic budget rail",
                    voltage_v=5.0,
                    continuous_limit_a=1.0,
                    peak_limit_a=1.5,
                    peak_duration_limit_s=0.1,
                    loads=(
                        PowerLoad(
                            id="load",
                            basis="Synthetic budget load",
                            steady_a=0.1,
                            startup_a=0.2,
                            startup_s=0.001,
                        ),
                    ),
                ),
            ),
            startup=(
                transient_case(
                    "startup",
                    (
                        SimulationMeasure(
                            id="peak-current",
                            expression="i(vrail)",
                            statistic="max",
                            unit="A",
                            start=0.0,
                            stop=0.01,
                            maximum=1.5,
                        ),
                    ),
                ),
            ),
            steady_state=(
                transient_case(
                    "steady-state",
                    (
                        SimulationMeasure(
                            id="average-current",
                            expression="i(vrail)",
                            statistic="avg",
                            unit="A",
                            start=0.001,
                            stop=0.01,
                            maximum=1.0,
                        ),
                        SimulationMeasure(
                            id="average-power",
                            expression="v(supply)*i(vrail)",
                            statistic="avg",
                            unit="W",
                            start=0.001,
                            stop=0.01,
                            maximum=5.0,
                        ),
                    ),
                ),
            ),
        ),
        power_connectivity=power_connectivity,
        high_frequency=AnalysisNotApplicable(
            mode="not_applicable", reason="Synthetic contract scope"
        ),
    )


def test_authored_power_sources_and_loads_match_the_synthetic_netlist() -> None:
    checks = _checks(power_connectivity_requirement())

    assert all(item.status == "PASS" for item in checks.values())
    assert checks["power-connectivity/supply/source/approved-inputs"].status == "PASS"
    assert checks["power-connectivity/supply/load/load"].status == "PASS"


@pytest.mark.parametrize(
    ("fault", "check_id"),
    (
        ("source-wrong-net", "power-connectivity/supply/source/approved-inputs"),
        ("load-wrong-net", "power-connectivity/supply/load/load"),
        ("source-dnp", "power-connectivity/supply/source/approved-inputs"),
        ("source-identity-wrong", "power-connectivity/supply/source/approved-inputs"),
    ),
)
def test_power_connectivity_faults_fail_the_mapped_check(
    fault: PowerConnectivityFault, check_id: str
) -> None:
    checks = _checks(power_connectivity_requirement(), fault)

    assert checks[check_id].status == "FAIL"


def test_any_approved_source_allows_one_populated_alternative() -> None:
    requirement = power_connectivity_requirement(source_selection="any")

    one_available = _checks(requirement, "source-dnp")
    none_available = _checks(requirement, "all-sources-dnp")

    check_id = "power-connectivity/supply/source/approved-inputs"
    assert one_available[check_id].status == "PASS"
    assert none_available[check_id].status == "FAIL"


def test_connector_supply_coverage_catches_a_pin_omitted_from_an_any_source_map() -> None:
    requirement = power_connectivity_requirement(
        source_selection="any",
        connector_supply_scope="all_reviewed_connector_supply_pins",
    )
    rail = requirement.rails[0]
    source_group = rail.source_groups[0]
    reduced_group = source_group.model_copy(update={"endpoints": source_group.endpoints[:1]})
    reduced_rail = rail.model_copy(update={"source_groups": (reduced_group,)})
    reduced_map = requirement.model_copy(update={"rails": (reduced_rail,)})
    coverage = connector_supply_coverage((("J40.1", "VIN_IN", None), ("J41.1", "VIN_IN", None)))

    source_check = {
        item.id: item
        for item in power_connectivity_checks(reduced_map, power_connectivity_netlist())
    }["power-connectivity/supply/source/approved-inputs"]
    coverage_check = power_connectivity_connector_supply_coverage_check(reduced_map, coverage)

    assert source_check.status == "PASS"
    assert coverage_check.id == "power-connectivity/connector-supply-coverage"
    assert coverage_check.status == "FAIL"
    assert "J41.1" in coverage_check.detail
    assert "netlist sha256=" + "a" * 64 in coverage_check.detail


def test_connector_supply_coverage_accepts_a_reasoned_native_open_pin() -> None:
    requirement = power_connectivity_requirement(
        connector_supply_scope="all_reviewed_connector_supply_pins"
    )
    rail = requirement.rails[0]
    group = rail.source_groups[0].model_copy(
        update={"endpoints": rail.source_groups[0].endpoints[:1]}
    )
    reduced_rail = rail.model_copy(update={"source_groups": (group,)})
    requirement = requirement.model_copy(update={"rails": (reduced_rail,)})
    coverage = connector_supply_coverage(
        (("J40.1", "VIN_IN", None), ("J41.1", None, "This optional power contact is unused."))
    )

    check = power_connectivity_connector_supply_coverage_check(requirement, coverage)

    assert check.status == "PASS"
    assert "All 1 source-reviewed connector supply pins" in check.detail


def test_connector_supply_coverage_ignores_non_supply_roles_and_is_order_stable() -> None:
    requirement = power_connectivity_requirement(
        connector_supply_scope="all_reviewed_connector_supply_pins"
    )
    coverage = connector_supply_coverage((("J40.1", "VIN_IN", None), ("J41.1", "VIN_IN", None)))
    first_entry, second_entry = coverage.entries
    signal_pin = second_entry.mapped_pins[0].model_copy(update={"role": "signal"})
    signal_entry = second_entry.model_copy(update={"mapped_pins": (signal_pin,)})
    reordered = coverage.model_copy(update={"entries": (second_entry, first_entry)})

    first = power_connectivity_connector_supply_coverage_check(requirement, coverage)
    second = power_connectivity_connector_supply_coverage_check(requirement, reordered)
    signal_role_check = power_connectivity_connector_supply_coverage_check(
        requirement,
        coverage.model_copy(update={"entries": (first_entry, signal_entry)}),
    )

    assert first == second
    assert first.status == "PASS"
    assert "All 2 source-reviewed connector supply pins" in first.detail
    assert signal_role_check.status == "PASS"
    assert "All 1 source-reviewed connector supply pins" in signal_role_check.detail


def test_connector_supply_coverage_rejects_open_reasons_with_native_net_assignments() -> None:
    requirement = power_connectivity_requirement(
        connector_supply_scope="all_reviewed_connector_supply_pins"
    )
    coverage = connector_supply_coverage(
        (("J40.1", "VIN_IN", "This pin is expected to be unconnected."),)
    )

    check = power_connectivity_connector_supply_coverage_check(requirement, coverage)

    assert check.status == "FAIL"
    assert "remain net-assigned=['J40.1']" in check.detail


def test_connector_supply_coverage_rejects_a_reasoned_open_pin_left_in_the_power_map() -> None:
    requirement = power_connectivity_requirement(
        connector_supply_scope="all_reviewed_connector_supply_pins"
    )
    coverage = connector_supply_coverage(
        (("J40.1", "VIN_IN", None), ("J41.1", None, "This optional power contact is unused."))
    )

    check = power_connectivity_connector_supply_coverage_check(requirement, coverage)

    assert check.status == "FAIL"
    assert "reasoned-open supply pins remain" in check.detail


def test_connector_supply_coverage_checks_every_any_group_pin_against_its_rail() -> None:
    requirement = power_connectivity_requirement(
        source_selection="any",
        connector_supply_scope="all_reviewed_connector_supply_pins",
    )
    coverage = connector_supply_coverage(
        (("J40.1", "VIN_IN", None), ("J41.1", "WRONG_INPUT", None))
    )

    checks = {
        item.id: item
        for item in power_connectivity_checks(requirement, power_connectivity_netlist())
    }
    coverage_check = power_connectivity_connector_supply_coverage_check(requirement, coverage)

    assert checks["power-connectivity/supply/source/approved-inputs"].status == "PASS"
    assert coverage_check.status == "FAIL"
    assert "J41.1 assigned to WRONG_INPUT; expected VIN_IN" in coverage_check.detail


def test_connector_supply_coverage_requires_a_complete_source_review() -> None:
    requirement = power_connectivity_requirement(
        connector_supply_scope="all_reviewed_connector_supply_pins"
    )
    coverage = connector_supply_coverage((), status="INCOMPLETE")

    check = power_connectivity_connector_supply_coverage_check(requirement, coverage)

    assert check.status == "FAIL"
    assert "connector coverage status=INCOMPLETE" in check.detail


def test_connector_supply_coverage_requires_the_interface_catalog_identity() -> None:
    requirement = power_connectivity_requirement(
        connector_supply_scope="all_reviewed_connector_supply_pins"
    )
    coverage = connector_supply_coverage((("J40.1", "VIN_IN", None),)).model_copy(
        update={"interface_catalog_sha256": None}
    )

    check = power_connectivity_connector_supply_coverage_check(requirement, coverage)

    assert check.status == "FAIL"
    assert "lack a source-bound interface-catalog identity" in check.detail


def test_retained_power_replay_rechecks_source_bound_connector_supply_coverage(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    requirement = power_connectivity_requirement(
        connector_supply_scope="all_reviewed_connector_supply_pins"
    )
    contract = _contract_with_power_map(requirement)
    root = Path("/synthetic-checkout")
    config = ProjectConfig.model_construct()
    netlist_sha256 = "d" * 64
    project_manifest_sha256 = "e" * 64
    coverage_check = ElectricalCheck(
        id="power-connectivity/connector-supply-coverage",
        status="FAIL",
        detail="Synthetic omitted supply map endpoint.",
    )
    captured: list[tuple[object, ...]] = []

    def capture_coverage_check(*args: object, **kwargs: object) -> ElectricalCheck:
        captured.append((*args, kwargs))
        return coverage_check

    monkeypatch.setattr(
        electrical_netlist_contract_replay,
        "source_bound_power_connectivity_connector_supply_coverage_check",
        capture_coverage_check,
    )

    checks = electrical_netlist_contract_replay._retained_power_connectivity_checks(
        root,
        config,
        contract,
        power_connectivity_netlist(),
        netlist_sha256,
        project_manifest_sha256,
    )

    assert len(captured) == 1
    assert captured[0][:3] == (root, config, requirement)
    assert captured[0][4] == {
        "netlist_sha256": netlist_sha256,
        "project_manifest_sha256": project_manifest_sha256,
    }
    assert coverage_check in checks


def test_power_connectivity_map_matches_budget_rail_and_load_ids() -> None:
    source_rail = power_connectivity_requirement().rails[0]
    mapped = PowerConnectivityAnalysis(
        basis="Synthetic connectivity map matched to its budget",
        rails=(
            PowerConnectivityRailRequirement(
                id="supply",
                basis="Existing budget rail with exact schematic membership",
                net="VIN_IN",
                source_groups=source_rail.source_groups,
                loads=(
                    PowerLoadConnectivityRequirement(
                        id="load",
                        basis="Existing budget load covers both selected components",
                        endpoints=tuple(
                            endpoint for load in source_rail.loads for endpoint in load.endpoints
                        ),
                    ),
                ),
            ),
        ),
    )
    contract = _contract_with_power_map(mapped)
    validated = ElectricalAnalysisContract.model_validate_json(contract.model_dump_json())
    assert validated.power_connectivity is not None

    raw = json.loads(contract.model_dump_json())
    raw["power_connectivity"]["rails"][0]["loads"][0]["id"] = "unbudgeted-load"
    with pytest.raises(ValueError, match="load IDs must match"):
        ElectricalAnalysisContract.model_validate_json(json.dumps(raw))
