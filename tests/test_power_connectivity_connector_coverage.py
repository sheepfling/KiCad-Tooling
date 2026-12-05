"""Project-mapped connector supplies must be covered by power requirements."""

from __future__ import annotations

import pytest

from kicad_tooling.hwrepo.connector_coverage_models import (
    ConnectorCoverageEntry,
    ConnectorCoverageReport,
    ConnectorMappedPinEvidence,
)
from kicad_tooling.hwrepo.electrical_report_models import (
    BoundElectricalInputs,
    ElectricalInputDigest,
)
from kicad_tooling.hwrepo.models import NetlistContract
from kicad_tooling.hwrepo.power_connectivity import power_connectivity_checks
from kicad_tooling.hwrepo.power_connectivity_coverage import (
    power_connectivity_connector_coverage_check,
)
from kicad_tooling.hwrepo.power_connectivity_models import (
    PowerConnectivityAnalysis,
)
from tests.electrical_power_connectivity_support import (
    power_connectivity_netlist,
    power_connectivity_requirement,
)

pytestmark = [
    pytest.mark.design_lint,
    pytest.mark.connector_lint,
    pytest.mark.interface_lint,
    pytest.mark.power_lint,
]

_CATALOG_PATH = "catalog/interfaces.json"
_CATALOG_SHA256 = "a" * 64


def _mapped_supply(
    reference: str,
    net: str | None,
    *,
    unconnected_reason: str | None = None,
) -> ConnectorMappedPinEvidence:
    return ConnectorMappedPinEvidence(
        interface_pin_number="1",
        interface_signal="VIN",
        component_pin=f"{reference}.1",
        role="supply",
        direction="passive",
        voltage_domain="input-power",
        symbol_function="1",
        unconnected_reason=unconnected_reason,
        nets=() if net is None else (net,),
    )


def _coverage(
    *,
    second_net: str | None = "VIN_IN",
    second_reason: str | None = None,
    status: str = "COMPLETE",
) -> ConnectorCoverageReport:
    return ConnectorCoverageReport(
        status=status,
        scope="Synthetic reviewed connector inventory",
        inventory_review_basis="The complete synthetic connector inventory was reviewed",
        interface_catalog_path=_CATALOG_PATH,
        interface_catalog_sha256=_CATALOG_SHA256,
        entries=(
            ConnectorCoverageEntry(
                reference="J40",
                status="COVERED",
                interface_id="synthetic-power-input",
                basis="Synthetic approved power-input map",
                interface_pin_map={"1": "1"},
                mapped_pins=(_mapped_supply("J40", "VIN_IN"),),
            ),
            ConnectorCoverageEntry(
                reference="J41",
                status="COVERED",
                interface_id="synthetic-power-input",
                basis="Synthetic approved power-input map",
                interface_pin_map={"1": "1"},
                mapped_pins=(_mapped_supply("J41", second_net, unconnected_reason=second_reason),),
            ),
        ),
    )


def _inputs(*, include_catalog: bool = True) -> BoundElectricalInputs:
    entries = (
        (
            ElectricalInputDigest(
                source_path=_CATALOG_PATH,
                source_sha256=_CATALOG_SHA256,
                roles=("connector-interface-catalog",),
            ),
        )
        if include_catalog
        else ()
    )
    return BoundElectricalInputs(entries=entries)


def _any_source_without_j41() -> PowerConnectivityAnalysis:
    requirement = power_connectivity_requirement(source_selection="any")
    rail = requirement.rails[0]
    group = rail.source_groups[0]
    return requirement.model_copy(
        update={
            "rails": (
                rail.model_copy(
                    update={
                        "source_groups": (
                            group.model_copy(update={"endpoints": group.endpoints[:1]}),
                        )
                    }
                ),
            )
        }
    )


def _with_open_j41(observed: NetlistContract) -> NetlistContract:
    return observed.model_copy(
        update={
            "nets": {
                net: tuple(pin for pin in pins if pin != "J41.1")
                for net, pins in observed.nets.items()
                if any(pin != "J41.1" for pin in pins)
            },
            "pin_functions": {**observed.pin_functions, "J41.1": "1"},
        }
    )


def test_all_connected_mapped_connector_supplies_are_covered() -> None:
    check = power_connectivity_connector_coverage_check(
        power_connectivity_requirement(),
        power_connectivity_netlist(),
        _coverage(),
        _inputs(),
    )

    assert check.status == "PASS"
    assert "all 2 source-matched connected connector supply contacts" in check.detail


def test_unlisted_mapped_supply_is_a_coverage_gap_even_when_an_alternative_passes() -> None:
    requirement = _any_source_without_j41()
    observed = power_connectivity_netlist()
    assert all(row.status == "PASS" for row in power_connectivity_checks(requirement, observed))

    check = power_connectivity_connector_coverage_check(
        requirement, observed, _coverage(), _inputs()
    )

    assert check.status == "NOT_CONFIGURED"
    assert "J41.1" in check.detail
    assert "requirements-coverage gap" in check.detail


def test_connector_net_must_match_its_authored_power_rail() -> None:
    requirement = power_connectivity_requirement().model_copy(
        update={
            "rails": (
                power_connectivity_requirement()
                .rails[0]
                .model_copy(update={"net": "VIN_REVIEWED"}),
            )
        }
    )

    check = power_connectivity_connector_coverage_check(
        requirement,
        power_connectivity_netlist(),
        _coverage(),
        _inputs(),
    )

    assert check.status == "NOT_CONFIGURED"
    assert "net mismatches" in check.detail
    assert "VIN_REVIEWED" in check.detail


def test_explicitly_open_mapped_supply_is_an_authored_disposition() -> None:
    observed = _with_open_j41(power_connectivity_netlist())
    coverage = _coverage(second_net=None, second_reason="Synthetic spare input contact")
    check = power_connectivity_connector_coverage_check(
        _any_source_without_j41(), observed, coverage, _inputs()
    )

    assert check.status == "PASS"
    assert "1 mapped supply contacts have explicit unconnected reasons" in check.detail


def test_open_mapped_supply_without_reason_does_not_pass_coverage() -> None:
    observed = _with_open_j41(power_connectivity_netlist())
    check = power_connectivity_connector_coverage_check(
        _any_source_without_j41(),
        observed,
        _coverage(second_net=None),
        _inputs(),
    )

    assert check.status == "NOT_CONFIGURED"
    assert "J41.1 (no unique net or open-pin reason)" in check.detail


def test_incomplete_connector_inventory_is_not_treated_as_complete() -> None:
    check = power_connectivity_connector_coverage_check(
        power_connectivity_requirement(),
        power_connectivity_netlist(),
        _coverage(status="UNDECLARED"),
        _inputs(),
    )

    assert check.status == "NOT_CONFIGURED"
    assert "inventory status is UNDECLARED" in check.detail


def test_interface_catalog_must_be_in_the_bound_electrical_inputs() -> None:
    check = power_connectivity_connector_coverage_check(
        power_connectivity_requirement(),
        power_connectivity_netlist(),
        _coverage(),
        _inputs(include_catalog=False),
    )

    assert check.status == "NOT_RUN"
    assert "not source-bound" in check.detail


def test_stale_mapped_pin_assignment_is_not_accepted() -> None:
    coverage = _coverage()
    first = coverage.entries[0]
    stale = first.mapped_pins[0].model_copy(update={"nets": ("STALE_NET",)})
    stale_entry = first.model_copy(update={"mapped_pins": (stale,)})
    stale_coverage = coverage.model_copy(update={"entries": (stale_entry, *coverage.entries[1:])})

    check = power_connectivity_connector_coverage_check(
        power_connectivity_requirement(),
        power_connectivity_netlist(),
        stale_coverage,
        _inputs(),
    )

    assert check.status == "NOT_CONFIGURED"
    assert "J40.1 (stale or unmatched pin evidence)" in check.detail
