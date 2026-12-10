"""Run authored connector coverage against exact-version native DB9 netlists."""

from __future__ import annotations

import json
import os
from pathlib import Path

import pytest

from kicad_tooling.ci_hosted_connector_return_context import (
    prepare_connector_return_fixture_context,
)
from kicad_tooling.ci_hosted_connector_return_returns import verify_numbered_pwm_return_cases
from kicad_tooling.ci_hosted_support import HostedLog
from kicad_tooling.hwrepo.connector_coverage_models import (
    ConnectorInterfaceReview,
    ConnectorInventoryReview,
)
from kicad_tooling.hwrepo.contracts import read_model, write_model
from kicad_tooling.hwrepo.electrical import pin_relationship_checks, selected_config
from kicad_tooling.hwrepo.evidence import digest
from kicad_tooling.hwrepo.grounding_connector_return_coverage import (
    source_bound_grounding_connector_return_coverage_check,
)
from kicad_tooling.hwrepo.grounding_models import GroundDomain, GroundingAnalysis
from kicad_tooling.hwrepo.interface_catalog_models import (
    InterfacePin,
    InterfaceRecord,
    InterfacesCatalog,
)
from kicad_tooling.hwrepo.models import (
    DesignLintPolicy,
    PinConnectivityAnalysis,
    PinRelationshipRule,
    ProjectManifest,
)
from kicad_tooling.hwrepo.pin_connectivity_coverage import (
    source_bound_connector_pin_connectivity_coverage_check,
)
from kicad_tooling.hwrepo.power_connectivity_coverage import (
    source_bound_power_connectivity_connector_supply_coverage_check,
)
from kicad_tooling.hwrepo.power_connectivity_models import (
    PowerConnectivityAnalysis,
    PowerConnectivityRailRequirement,
    PowerLoadConnectivityRequirement,
    PowerPinEndpointRequirement,
    PowerSourceGroupRequirement,
)
from tests.native_fixture_support import assert_native_fixture_mounts
from tests.synthetic_design_lint_project import (
    PINNED_NATIVE_KICAD_IMAGES,
    synthetic_design_lint_project,
)

pytestmark = [
    pytest.mark.design_lint,
    pytest.mark.connector_lint,
    pytest.mark.evidence_lint,
    pytest.mark.power_lint,
    pytest.mark.return_path_lint,
    pytest.mark.native_kicad,
    pytest.mark.slow,
]

_FAULT = "four-db9-pwm-fault"
_CONTROL = "four-db9-pwm-control"
_CASE_NAMES = (_FAULT, _CONTROL)


def _author_complete_db9_review(root: Path, project: str) -> Path:
    """Write a synthetic nine-pin interface and complete connector inventory review."""
    interface = InterfaceRecord(
        id="synthetic-db9",
        revision="fixture-1",
        pins=tuple(
            InterfacePin(
                number=str(number),
                signal="SYNTHETIC_SUPPLY" if number == 1 else f"CONTACT_{number}",
                role=("supply" if number == 1 else "return" if number in (7, 9) else "signal"),
                direction="bidirectional",
                voltage_domain="synthetic",
                mating=f"CONTACT_{number}",
                orientation="straight",
                mechanical_clearance="synthetic native fixture",
            )
            for number in range(1, 10)
        ),
    )
    write_model(
        root / "catalog/interfaces.json",
        InterfacesCatalog(schema_version="1", interfaces=(interface,)),
    )
    manifest_path = root / f"projects/{project}/project.json"
    manifest = read_model(manifest_path, ProjectManifest)
    write_model(
        manifest_path,
        manifest.model_copy(
            update={
                "interfaces": (interface.id,),
                "connector_inventory_review": ConnectorInventoryReview(
                    basis="The tooling-owned native fixture contains the full four-DB9 inventory."
                ),
                "connector_reviews": tuple(
                    ConnectorInterfaceReview(
                        reference=f"J{reference}",
                        disposition="interface",
                        basis="Synthetic DB9 fixture pinout; no external board source is used.",
                        interface_id=interface.id,
                        pin_map={str(number): str(number) for number in range(1, 10)},
                    )
                    for reference in range(1, 5)
                ),
            }
        ),
    )
    return manifest_path


def _return_requirement() -> PinConnectivityAnalysis:
    return_pins = tuple(f"J{reference}.{pin}" for reference in range(1, 5) for pin in (7, 9))
    exceptions = {
        f"J{reference}.{pin}": (
            "This synthetic contract tests connector return continuity only; "
            "it does not assert relationships for this signal contact."
        )
        for reference in range(1, 5)
        for pin in (1, 2, 3, 4, 5, 6, 8)
    }
    return PinConnectivityAnalysis(
        basis="Synthetic authored requirement for common DB9 return pins.",
        scope="all_reviewed_connector_pins",
        rules=(
            PinRelationshipRule(
                id="four-db9-common-return",
                basis="The synthetic assembly requires all reviewed DB9 return contacts to share one net.",
                topology="common_net",
                pins=return_pins,
                net="0V PWM",
            ),
        ),
        connector_pin_review_exceptions=exceptions,
    )


def _connector_supply_map(*, omit_last_connector: bool) -> PowerConnectivityAnalysis:
    """Map the explicitly supply-role contact on each synthetic DB9 connector."""
    references = ("J1", "J2", "J3") if omit_last_connector else ("J1", "J2", "J3", "J4")
    sources = tuple(
        PowerPinEndpointRequirement(
            id=f"connector-{reference.casefold()}",
            reference=reference,
            symbol="Lint:DB9",
            footprint="Synthetic:DB9",
            pins=(f"{reference}.1",),
        )
        for reference in references
    )
    return PowerConnectivityAnalysis(
        basis="Synthetic map of the reviewed connector supply-role contacts.",
        connector_supply_scope="all_reviewed_connector_supply_pins",
        rails=(
            PowerConnectivityRailRequirement(
                id="synthetic-supply",
                basis="Synthetic connector supply coverage only.",
                net="SIGNAL1",
                source_groups=(
                    PowerSourceGroupRequirement(
                        id="connector-options",
                        basis="Any reviewed connector can serve as the synthetic source.",
                        selection="any",
                        endpoints=sources,
                    ),
                ),
                loads=(
                    PowerLoadConnectivityRequirement(
                        id="fixture-load",
                        basis="Synthetic load endpoint keeps the rail map complete.",
                        endpoints=(
                            PowerPinEndpointRequirement(
                                id="fixture-load-pin",
                                reference="J1",
                                symbol="Lint:DB9",
                                footprint="Synthetic:DB9",
                                pins=("J1.2",),
                            ),
                        ),
                    ),
                ),
            ),
        ),
    )


@pytest.mark.skipif(
    os.environ.get("KICAD_RUN_NATIVE_CONNECTOR_FIXTURES") != "1",
    reason="digest-pinned native connector fixtures run in package acceptance",
)
@pytest.mark.parametrize(
    ("project", "version"),
    (("controller", "10.0.0"), ("raspberry-pi-status-led", "10.0.5")),
)
def test_source_bound_pin_coverage_checks_native_db9_fault_and_control(
    tmp_path: Path,
    project: str,
    version: str,
) -> None:
    image = PINNED_NATIVE_KICAD_IMAGES[version]
    root, _summary = synthetic_design_lint_project(
        tmp_path,
        DesignLintPolicy(),
        project_id=project,
        kicad_version=version,
        image=image,
    )
    manifest_path = _author_complete_db9_review(root, project)
    config = selected_config(root, project)
    assert (config.kicad_version, config.image) == (version, image)

    log = HostedLog(root, f"native-db9-pin-coverage-{project}")
    context = prepare_connector_return_fixture_context(
        root,
        project=project,
        image=config.image,
        log=log,
        case_names=_CASE_NAMES,
    )
    verify_numbered_pwm_return_cases(context)

    events = tuple(json.loads(line) for line in log.events.read_text(encoding="utf-8").splitlines())
    native_export = next(
        item
        for item in events
        if item.get("stage") == "connector-return-fixture/native-export"
        and item.get("status") == "PASS"
    )
    assert native_export["kicad_version"] == version
    assert_native_fixture_mounts(root, native_export["command_receipt"])

    requirement = _return_requirement()
    manifest_sha256 = digest(manifest_path)
    catalog_sha256 = digest(root / "catalog/interfaces.json")
    coverage_results = {}
    relationship_results = {}
    for case in _CASE_NAMES:
        observed = context.observed_contracts[case, "first"]
        netlist_path = context.scratch / "output" / f"{case}.first.netlist.xml"
        assert digest(netlist_path) == context.netlist_hashes[case, "first"]
        coverage_results[case] = source_bound_connector_pin_connectivity_coverage_check(
            root,
            config,
            requirement,
            observed,
            netlist_sha256=context.netlist_hashes[case, "first"],
            project_manifest_sha256=manifest_sha256,
        )
        relationship_results[case] = pin_relationship_checks(requirement, observed)[0]

    for result in coverage_results.values():
        assert result.status == "PASS"
        assert "36 source-reviewed connector pins" in result.detail
        assert manifest_sha256 in result.detail
        assert f"interface catalog catalog/interfaces.json sha256={catalog_sha256}" in result.detail
    supply_map = _connector_supply_map(omit_last_connector=False)
    incomplete_supply_map = _connector_supply_map(omit_last_connector=True)
    supply_coverage_results = {}
    incomplete_supply_coverage_results = {}
    for case in _CASE_NAMES:
        observed = context.observed_contracts[case, "first"]
        netlist_sha256 = context.netlist_hashes[case, "first"]
        supply_coverage_results[case] = (
            source_bound_power_connectivity_connector_supply_coverage_check(
                root,
                config,
                supply_map,
                observed,
                netlist_sha256=netlist_sha256,
                project_manifest_sha256=manifest_sha256,
            )
        )
        incomplete_supply_coverage_results[case] = (
            source_bound_power_connectivity_connector_supply_coverage_check(
                root,
                config,
                incomplete_supply_map,
                observed,
                netlist_sha256=netlist_sha256,
                project_manifest_sha256=manifest_sha256,
            )
        )
    for result in supply_coverage_results.values():
        assert result.status == "PASS"
        assert "All 4 source-reviewed connector supply pins" in result.detail
        assert manifest_sha256 in result.detail
        assert f"interface catalog catalog/interfaces.json sha256={catalog_sha256}" in result.detail
    for result in incomplete_supply_coverage_results.values():
        assert result.status == "FAIL"
        assert "J4.1" in result.detail
    return_pins = tuple(f"J{reference}.{number}" for reference in range(1, 5) for number in (7, 9))
    complete_grounding = GroundingAnalysis(
        basis="Synthetic reviewed DB9 return domains",
        domains=(GroundDomain(net="0V PWM", pins=return_pins),),
        connector_return_scope="all_reviewed_connector_return_pins",
    )
    partial_grounding = complete_grounding.model_copy(
        update={"domains": (GroundDomain(net="0V PWM", pins=return_pins[:-1]),)}
    )
    return_coverage_results = {}
    partial_return_coverage_results = {}
    for case in _CASE_NAMES:
        observed = context.observed_contracts[case, "first"]
        netlist_sha256 = context.netlist_hashes[case, "first"]
        return_coverage_results[case] = source_bound_grounding_connector_return_coverage_check(
            root,
            config,
            complete_grounding,
            observed,
            netlist_sha256=netlist_sha256,
            project_manifest_sha256=manifest_sha256,
        )
        partial_return_coverage_results[case] = (
            source_bound_grounding_connector_return_coverage_check(
                root,
                config,
                partial_grounding,
                observed,
                netlist_sha256=netlist_sha256,
                project_manifest_sha256=manifest_sha256,
            )
        )
    for result in return_coverage_results.values():
        assert result.status == "PASS"
        assert "All 8 source-reviewed connector return-role pins" in result.detail
        assert manifest_sha256 in result.detail
        assert f"interface catalog catalog/interfaces.json sha256={catalog_sha256}" in result.detail
    for result in partial_return_coverage_results.values():
        assert result.status == "FAIL"
        assert "J4.9" in result.detail
    incomplete_requirement = requirement.model_copy(
        update={
            "connector_pin_review_exceptions": {
                pin: reason
                for pin, reason in requirement.connector_pin_review_exceptions.items()
                if pin != "J1.8"
            }
        }
    )
    incomplete_coverage = source_bound_connector_pin_connectivity_coverage_check(
        root,
        config,
        incomplete_requirement,
        context.observed_contracts[_CONTROL, "first"],
        netlist_sha256=context.netlist_hashes[_CONTROL, "first"],
        project_manifest_sha256=manifest_sha256,
    )
    assert incomplete_coverage.status == "FAIL"
    assert "uncovered=['J1.8']" in incomplete_coverage.detail
    assert relationship_results[_FAULT].status == "FAIL"
    assert relationship_results[_CONTROL].status == "PASS"
