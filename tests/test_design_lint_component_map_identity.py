"""Authored component-map identity and freshness routing contracts."""

from __future__ import annotations

from inspect import signature
from pathlib import Path
from typing import get_args

import pytest

from kicad_tooling.hwrepo.connector_coverage_models import ConnectorCoverageReport
from kicad_tooling.hwrepo.connector_return_distribution_models import (
    ConnectorReturnDistributionCoverageReport,
    ConnectorReturnDistributionMap,
)
from kicad_tooling.hwrepo.crystal_network_models import (
    CrystalNetworkCoverageReport,
    CrystalNetworkMap,
)
from kicad_tooling.hwrepo.design_lint_component_coverage import (
    ComponentMapCoverage,
    ComponentMapCoverageInputs,
    ComponentMapCoverageRequest,
    resolve_component_map_coverage,
)
from kicad_tooling.hwrepo.design_lint_component_map_identity import (
    ComponentCoverageMap,
    component_map_sha256,
)
from kicad_tooling.hwrepo.i2c_address_models import I2cAddressCoverageReport, I2cAddressMap
from kicad_tooling.hwrepo.model_primitives import Digest
from kicad_tooling.hwrepo.models import DesignLintPolicy, NetlistContract
from kicad_tooling.hwrepo.rc_filter_models import RcFilterCoverageReport, RcFilterMap
from kicad_tooling.hwrepo.regulator_feedback_models import (
    RegulatorFeedbackCoverageReport,
    RegulatorFeedbackMap,
)
from kicad_tooling.hwrepo.signal_divider_models import SignalDividerCoverageReport, SignalDividerMap

pytestmark = [pytest.mark.design_lint, pytest.mark.evidence_lint, pytest.mark.architecture]

_NETLIST_SHA256: Digest = "a" * 64
_CATALOG_SHA256: Digest = "c" * 64
_STALE_MAP_SHA256: Digest = "f" * 64
_REPOSITORY = Path(__file__).resolve().parents[1]


def _maps() -> dict[str, ComponentCoverageMap]:
    return {
        "i2c_address": I2cAddressMap.model_construct(basis="test", segments=()),
        "crystal_network": CrystalNetworkMap.model_construct(basis="test", networks=()),
        "regulator_feedback": RegulatorFeedbackMap.model_construct(basis="test", regulators=()),
        "signal_divider": SignalDividerMap.model_construct(basis="test", dividers=()),
        "rc_filter": RcFilterMap.model_construct(filters=()),
        "connector_return_distribution": ConnectorReturnDistributionMap.model_construct(
            requirements=()
        ),
    }


def _policy(maps: dict[str, ComponentCoverageMap]) -> DesignLintPolicy:
    address_map = maps["i2c_address"]
    crystal_map = maps["crystal_network"]
    feedback_map = maps["regulator_feedback"]
    divider_map = maps["signal_divider"]
    filter_map = maps["rc_filter"]
    distribution_map = maps["connector_return_distribution"]
    assert isinstance(address_map, I2cAddressMap)
    assert isinstance(crystal_map, CrystalNetworkMap)
    assert isinstance(feedback_map, RegulatorFeedbackMap)
    assert isinstance(divider_map, SignalDividerMap)
    assert isinstance(filter_map, RcFilterMap)
    assert isinstance(distribution_map, ConnectorReturnDistributionMap)
    return DesignLintPolicy(
        i2c_address_map=address_map,
        crystal_network_map=crystal_map,
        regulator_feedback_map=feedback_map,
        signal_divider_map=divider_map,
        rc_filter_map=filter_map,
        connector_return_distribution_map=distribution_map,
    )


def _coverage_inputs(map_hashes: dict[str, Digest]) -> ComponentMapCoverageInputs:
    return ComponentMapCoverageInputs(
        connector_coverage=ConnectorCoverageReport.model_construct(
            status="COMPLETE",
            scope="Synthetic source identity",
            netlist_sha256=_NETLIST_SHA256,
            inventory_review_basis="Synthetic independent review",
            interface_catalog_sha256=_CATALOG_SHA256,
        ),
        i2c_address_coverage=I2cAddressCoverageReport.model_construct(
            status="COMPLETE",
            map_sha256=map_hashes["i2c_address"],
            netlist_sha256=_NETLIST_SHA256,
        ),
        crystal_network_coverage=CrystalNetworkCoverageReport.model_construct(
            status="COMPLETE",
            map_sha256=map_hashes["crystal_network"],
            netlist_sha256=_NETLIST_SHA256,
        ),
        regulator_feedback_coverage=RegulatorFeedbackCoverageReport.model_construct(
            status="COMPLETE",
            map_sha256=map_hashes["regulator_feedback"],
            netlist_sha256=_NETLIST_SHA256,
        ),
        signal_divider_coverage=SignalDividerCoverageReport.model_construct(
            status="COMPLETE",
            map_sha256=map_hashes["signal_divider"],
            netlist_sha256=_NETLIST_SHA256,
        ),
        rc_filter_coverage=RcFilterCoverageReport.model_construct(
            status="COMPLETE",
            map_sha256=map_hashes["rc_filter"],
            netlist_sha256=_NETLIST_SHA256,
        ),
        connector_return_distribution_coverage=ConnectorReturnDistributionCoverageReport.model_construct(
            status="COMPLETE",
            map_sha256=map_hashes["connector_return_distribution"],
            netlist_sha256=_NETLIST_SHA256,
            interface_catalog_sha256=_CATALOG_SHA256,
        ),
    )


def _resolve(policy: DesignLintPolicy, inputs: ComponentMapCoverageInputs) -> ComponentMapCoverage:
    return resolve_component_map_coverage(
        ComponentMapCoverageRequest(
            policy=policy,
            observed=NetlistContract(components={}, nets={}),
            netlist_sha256=_NETLIST_SHA256,
            inputs=inputs,
        )
    )


def test_current_and_changed_authored_maps_route_all_six_coverage_reports() -> None:
    maps = _maps()
    current_hashes = {name: component_map_sha256(value) for name, value in maps.items()}
    policy = _policy(maps)

    stale = _resolve(policy, _coverage_inputs(dict.fromkeys(maps, _STALE_MAP_SHA256)))
    for report in (
        stale.i2c_address,
        stale.crystal_network,
        stale.regulator_feedback,
        stale.signal_divider,
        stale.rc_filter,
        stale.connector_return_distribution,
    ):
        assert report.status == "BLOCKED"
        assert report.map_sha256 == _STALE_MAP_SHA256
        assert report.netlist_sha256 == _NETLIST_SHA256
        assert report.entries == ()
        assert report.issue is not None and "authored map hash" in report.issue

    current = _resolve(policy, _coverage_inputs(current_hashes))
    assert {
        current.i2c_address.status,
        current.crystal_network.status,
        current.regulator_feedback.status,
        current.signal_divider.status,
        current.rc_filter.status,
        current.connector_return_distribution.status,
    } == {"COMPLETE"}


def test_missing_or_removed_authored_map_identity_blocks_active_coverage() -> None:
    address_map = I2cAddressMap.model_construct(basis="test", segments=())
    current_hash = component_map_sha256(address_map)
    report = I2cAddressCoverageReport(
        status="COMPLETE", map_sha256=current_hash, netlist_sha256=_NETLIST_SHA256
    )
    observed = NetlistContract(components={}, nets={})

    unbound = resolve_component_map_coverage(
        ComponentMapCoverageRequest(
            policy=DesignLintPolicy(i2c_address_map=address_map),
            observed=observed,
            netlist_sha256=_NETLIST_SHA256,
            inputs=ComponentMapCoverageInputs(
                i2c_address_coverage=report.model_copy(update={"map_sha256": None})
            ),
        )
    ).i2c_address
    assert unbound.status == "BLOCKED"
    assert unbound.map_sha256 is None
    assert unbound.entries == ()
    assert unbound.issue is not None and "authored map hash" in unbound.issue

    orphaned = resolve_component_map_coverage(
        ComponentMapCoverageRequest(
            policy=DesignLintPolicy(),
            observed=observed,
            netlist_sha256=_NETLIST_SHA256,
            inputs=ComponentMapCoverageInputs(i2c_address_coverage=report),
        )
    ).i2c_address
    assert orphaned.status == "BLOCKED"
    assert orphaned.map_sha256 == current_hash
    assert orphaned.entries == ()
    assert orphaned.issue is not None and "currently configured authored map" in orphaned.issue


@pytest.mark.parametrize(
    ("map_name", "coverage_field", "report_type", "result_field"),
    (
        ("i2c_address", "i2c_address_coverage", I2cAddressCoverageReport, "i2c_address"),
        (
            "crystal_network",
            "crystal_network_coverage",
            CrystalNetworkCoverageReport,
            "crystal_network",
        ),
        (
            "regulator_feedback",
            "regulator_feedback_coverage",
            RegulatorFeedbackCoverageReport,
            "regulator_feedback",
        ),
        (
            "signal_divider",
            "signal_divider_coverage",
            SignalDividerCoverageReport,
            "signal_divider",
        ),
        ("rc_filter", "rc_filter_coverage", RcFilterCoverageReport, "rc_filter"),
        (
            "connector_return_distribution",
            "connector_return_distribution_coverage",
            ConnectorReturnDistributionCoverageReport,
            "connector_return_distribution",
        ),
    ),
)
def test_not_requested_coverage_binds_each_configured_map(
    map_name: str,
    coverage_field: str,
    report_type: type,
    result_field: str,
) -> None:
    maps = _maps()
    expected_map_sha256 = component_map_sha256(maps[map_name])
    inputs = ComponentMapCoverageInputs(**{coverage_field: report_type()})

    coverage = getattr(_resolve(_policy(maps), inputs), result_field)

    assert coverage.status == "BLOCKED"
    assert coverage.map_sha256 == expected_map_sha256
    assert coverage.issue is not None and "no source-bound comparison coverage" in coverage.issue


def test_component_map_identity_has_one_typed_owner_used_by_all_scanners() -> None:
    owner = _REPOSITORY / "kicad_tooling" / "hwrepo" / "design_lint_component_map_identity.py"
    assert len(owner.read_text(encoding="utf-8").splitlines()) < 500
    assert get_args(ComponentCoverageMap) == (
        I2cAddressMap,
        CrystalNetworkMap,
        RegulatorFeedbackMap,
        SignalDividerMap,
        RcFilterMap,
        ConnectorReturnDistributionMap,
    )
    assert signature(component_map_sha256).parameters.keys() == {"requirements"}
    assert component_map_sha256.__annotations__["return"] == "Digest"

    for name in (
        "i2c_addressing.py",
        "crystal_networks.py",
        "regulator_feedback.py",
        "signal_dividers.py",
        "rc_filters.py",
        "connector_return_distribution.py",
    ):
        source = (_REPOSITORY / "kicad_tooling" / "hwrepo" / name).read_text(encoding="utf-8")
        assert "component_map_sha256(" in source, name
