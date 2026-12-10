"""Complete connector relationship coverage for production electrical contracts."""

from __future__ import annotations

from pathlib import Path

import pytest
from pydantic import ValidationError

from kicad_tooling.hwrepo import electrical_netlist_contract_replay
from kicad_tooling.hwrepo.analysis_state_models import AnalysisNotApplicable
from kicad_tooling.hwrepo.connector_coverage_models import (
    ConnectorCoverageEntry,
    ConnectorCoverageReport,
    ConnectorInterfaceReview,
    ConnectorInventoryReview,
    ConnectorMappedPinEvidence,
)
from kicad_tooling.hwrepo.contracts import write_model
from kicad_tooling.hwrepo.electrical_analysis_contract_models import ElectricalAnalysisContract
from kicad_tooling.hwrepo.electrical_report_models import ElectricalCheck
from kicad_tooling.hwrepo.interface_catalog_models import InterfacesCatalog
from kicad_tooling.hwrepo.netlist_contract_models import ComponentContract, NetlistContract
from kicad_tooling.hwrepo.pin_connectivity_coverage import (
    connector_pin_connectivity_coverage_check,
    source_bound_connector_pin_connectivity_coverage_check,
)
from kicad_tooling.hwrepo.pin_connectivity_models import (
    PinConnectivityAnalysis,
    PinRelationshipRule,
)
from kicad_tooling.hwrepo.project_models import (
    CatalogPaths,
    ComponentIdentity,
    IgnoredChecks,
    ProjectConfig,
    ProjectDiscovery,
    ProjectKind,
    SchematicValidationContract,
)
from tests.design_lint_fixtures.connector_coverage import interface_record, inventory_review

pytestmark = [
    pytest.mark.design_lint,
    pytest.mark.evidence_lint,
    pytest.mark.connector_lint,
    pytest.mark.return_path_lint,
]

_NETLIST_SHA256 = "a" * 64
_MANIFEST_SHA256 = "b" * 64


def _coverage(
    *,
    status: str = "COMPLETE",
    netlist_sha256: str | None = _NETLIST_SHA256,
    project_manifest_sha256: str | None = _MANIFEST_SHA256,
) -> ConnectorCoverageReport:
    return ConnectorCoverageReport(
        status=status,
        scope="Synthetic reviewed connector inventory",
        netlist_sha256=netlist_sha256,
        project_manifest_sha256=project_manifest_sha256,
        inventory_review_basis="Synthetic assembly connector inventory was reviewed.",
        entries=(
            ConnectorCoverageEntry(
                reference="J1",
                status="COVERED",
                interface_id="synthetic-port",
                basis="Synthetic connector pinout review.",
                interface_pin_map={"1": "1", "2": "2"},
                unlisted_pin_reasons={"3": "Pin 3 is outside this interface."},
                mapped_pins=(
                    ConnectorMappedPinEvidence(
                        interface_pin_number="1",
                        interface_signal="RETURN_A",
                        component_pin="J1.1",
                    ),
                    ConnectorMappedPinEvidence(
                        interface_pin_number="2",
                        interface_signal="RETURN_B",
                        component_pin="J1.2",
                    ),
                ),
            ),
        ),
    )


def _requirement(
    *, exceptions: dict[str, str] | None = None, scope: str = "all_reviewed_connector_pins"
) -> PinConnectivityAnalysis:
    return PinConnectivityAnalysis(
        basis="Synthetic project-authored connector pin relationship scope.",
        scope=scope,
        rules=(
            PinRelationshipRule(
                id="return-pair",
                basis="The external connector defines one reviewed return domain.",
                topology="common_net",
                pins=("J1.1", "J1.2"),
                net="RETURN",
            ),
        ),
        connector_pin_review_exceptions=exceptions or {},
    )


def _config(
    *,
    connector_reviews: tuple[ConnectorInterfaceReview, ...] = (),
    inventory_review: ConnectorInventoryReview | None = None,
) -> ProjectConfig:
    return ProjectConfig(
        schema_version="1",
        kind=ProjectKind.SCHEMATIC,
        assurance_profile="production",
        not_for_manufacture=False,
        project_id="synthetic",
        component_identity=ComponentIdentity(required=False, part_ids=()),
        toolchain_id="kicad-10",
        kicad_version="10.0.5",
        image="example.invalid/kicad@sha256:" + "c" * 64,
        project="projects/synthetic/synthetic.kicad_pro",
        source_roots=("projects/synthetic",),
        required_inputs=(),
        validation=SchematicValidationContract(
            kind=ProjectKind.SCHEMATIC,
            expected_ignored_checks=IgnoredChecks(erc=(), drc=()),
        ),
        connector_reviews=connector_reviews,
        connector_inventory_review=inventory_review,
    )


def _native_connector_netlist() -> NetlistContract:
    return NetlistContract(
        components={"J1": ComponentContract(value="Synthetic port", footprint="Connector:DB9")},
        nets={"RETURN_A": ("J1.1",), "RETURN_B": ("J1.2",)},
        component_symbols={"J1": "Connector:DB9"},
        component_pin_numbers={"J1": ("1", "2")},
    )


@pytest.mark.connector_lint
def test_every_reviewed_connector_pin_needs_a_rule_or_exact_reasoned_exception() -> None:
    check = connector_pin_connectivity_coverage_check(_requirement(), _coverage())

    assert check.id == "pin-connectivity/connector-coverage"
    assert check.status == "FAIL"
    assert "uncovered=['J1.3']" in check.detail
    assert _NETLIST_SHA256 in check.detail


@pytest.mark.connector_lint
def test_complete_connector_relationship_coverage_is_source_bound() -> None:
    check = connector_pin_connectivity_coverage_check(
        _requirement(
            exceptions={
                "J1.3": "Reserved signal is intentionally outside this assembly's contract."
            }
        ),
        _coverage(),
    )

    assert check.status == "PASS"
    assert "All 3 source-reviewed connector pins" in check.detail
    assert "2 rules, 1 exceptions" in check.detail
    assert _MANIFEST_SHA256 in check.detail


@pytest.mark.connector_lint
def test_catalog_backed_coverage_reports_the_interface_catalog_identity() -> None:
    catalog_sha256 = "c" * 64
    coverage = _coverage().model_copy(
        update={
            "interface_catalog_path": "catalog/interfaces.json",
            "interface_catalog_sha256": catalog_sha256,
        }
    )

    check = connector_pin_connectivity_coverage_check(
        _requirement(exceptions={"J1.3": "Reserved signal is outside this relation."}),
        coverage,
    )

    assert check.status == "PASS"
    assert f"interface catalog catalog/interfaces.json sha256={catalog_sha256}" in check.detail


@pytest.mark.connector_lint
def test_stale_connector_pin_exception_fails_coverage() -> None:
    check = connector_pin_connectivity_coverage_check(
        _requirement(exceptions={"J1.3": "Reserved pin disposition."}).model_copy(
            update={
                "connector_pin_review_exceptions": {
                    "J1.3": "Reserved pin disposition.",
                    "J9.1": "Old connector pin exception.",
                }
            }
        ),
        _coverage(),
    )

    assert check.status == "FAIL"
    assert "stale exceptions=['J9.1']" in check.detail


@pytest.mark.connector_lint
def test_unreviewed_connector_inventory_cannot_pass_pin_coverage() -> None:
    check = connector_pin_connectivity_coverage_check(
        _requirement(),
        _coverage(status="UNDECLARED"),
    )

    assert check.status == "FAIL"
    assert "connector coverage status=UNDECLARED" in check.detail


@pytest.mark.connector_lint
def test_source_hashes_are_required_for_connector_pin_coverage() -> None:
    check = connector_pin_connectivity_coverage_check(
        _requirement(exceptions={"J1.3": "Reserved pin disposition."}),
        _coverage(project_manifest_sha256=None),
    )

    assert check.status == "FAIL"
    assert "lacks its native netlist or project-manifest digest" in check.detail


def test_source_bound_coverage_rejects_undeclared_connector_candidates(tmp_path) -> None:
    check = source_bound_connector_pin_connectivity_coverage_check(
        tmp_path,
        _config(),
        _requirement(),
        _native_connector_netlist(),
        netlist_sha256=_NETLIST_SHA256,
        project_manifest_sha256=_MANIFEST_SHA256,
    )

    assert check.status == "FAIL"
    assert "connector coverage status=UNDECLARED" in check.detail
    assert _NETLIST_SHA256 in check.detail
    assert _MANIFEST_SHA256 in check.detail


def test_source_bound_coverage_accepts_explicit_no_interface_inventory(tmp_path) -> None:
    config = _config(
        connector_reviews=(
            ConnectorInterfaceReview(
                reference="J1",
                disposition="not_applicable",
                basis="This schematic has a connector symbol reserved for a non-electrical fixture.",
            ),
        ),
        inventory_review=ConnectorInventoryReview(
            basis="The synthetic connector inventory has been reviewed."
        ),
    )
    spec = PinConnectivityAnalysis(
        basis="Synthetic pin-level contract outside this connector inventory.",
        scope="all_reviewed_connector_pins",
        rules=(
            PinRelationshipRule(
                id="internal-signal",
                basis="An internal signal pin remains covered.",
                topology="assigned",
                pins=("U1.1",),
            ),
        ),
    )

    check = source_bound_connector_pin_connectivity_coverage_check(
        tmp_path,
        config,
        spec,
        _native_connector_netlist(),
        netlist_sha256=_NETLIST_SHA256,
        project_manifest_sha256=_MANIFEST_SHA256,
    )

    assert check.status == "PASS"
    assert "All 0 source-reviewed connector pins" in check.detail


def test_source_bound_coverage_requires_every_catalogued_connector_pin(
    tmp_path: Path,
) -> None:
    catalog = tmp_path / "catalog"
    catalog.mkdir()
    write_model(
        catalog / "projects.json",
        ProjectDiscovery(
            catalogs=CatalogPaths(
                parts="catalog/parts.json",
                interfaces="catalog/interfaces.json",
                libraries="catalog/libraries.json",
                toolchains="catalog/toolchains.json",
                release_policies="catalog/release-policies.json",
            ),
            project_roots=("projects",),
        ),
    )
    write_model(
        catalog / "interfaces.json",
        InterfacesCatalog(schema_version="1", interfaces=(interface_record(),)),
    )
    config = _config(
        connector_reviews=(
            ConnectorInterfaceReview(
                reference="J1",
                disposition="interface",
                basis="Synthetic debug connector pinout was reviewed.",
                interface_id="debug-port",
                pin_map={"1": "1", "2": "2"},
                unlisted_pin_reasons={"3": "The shield contact is reviewed separately."},
            ),
        ),
        inventory_review=inventory_review(),
    ).model_copy(update={"interfaces": ("debug-port",)})
    observed = _native_connector_netlist().model_copy(
        update={
            "nets": {"RETURN": ("J1.1", "J1.2")},
            "component_pin_numbers": {"J1": ("1", "2", "3")},
        }
    )

    covered = source_bound_connector_pin_connectivity_coverage_check(
        tmp_path,
        config,
        _requirement(exceptions={"J1.3": "Shield reviewed separately."}),
        observed,
        netlist_sha256=_NETLIST_SHA256,
        project_manifest_sha256=_MANIFEST_SHA256,
    )
    uncovered = source_bound_connector_pin_connectivity_coverage_check(
        tmp_path,
        config,
        _requirement(),
        observed,
        netlist_sha256=_NETLIST_SHA256,
        project_manifest_sha256=_MANIFEST_SHA256,
    )

    assert covered.status == "PASS"
    assert "2 rules, 1 exceptions" in covered.detail
    assert uncovered.status == "FAIL"
    assert "uncovered=['J1.3']" in uncovered.detail


def test_pin_connectivity_exceptions_require_full_review_scope_and_cannot_overlap_rules() -> None:
    with pytest.raises(ValidationError, match="require all_reviewed_connector_pins scope"):
        _requirement(exceptions={"J1.3": "Reserved pin disposition."}, scope="selected_pins")

    with pytest.raises(ValidationError, match="both a relationship rule and an exception"):
        PinConnectivityAnalysis(
            basis="Synthetic project-authored connector pin relationship scope.",
            scope="all_reviewed_connector_pins",
            rules=(
                PinRelationshipRule(
                    id="return-pair",
                    basis="Reviewed return relationship.",
                    topology="common_net",
                    pins=("J1.1", "J1.2"),
                ),
            ),
            connector_pin_review_exceptions={"j1.1": "Conflicting exception."},
        )


def test_retained_production_replay_preserves_connector_coverage_failure(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    calls: list[tuple[tuple[object, ...], dict[str, object]]] = []
    coverage_check = ElectricalCheck(
        id="pin-connectivity/connector-coverage",
        status="FAIL",
        detail="Synthetic source-bound coverage failure: connector pin J1.3 is uncovered.",
    )

    def capture_coverage_check(*args: object, **kwargs: object) -> ElectricalCheck:
        calls.append((args, kwargs))
        return coverage_check

    monkeypatch.setattr(
        electrical_netlist_contract_replay,
        "source_bound_connector_pin_connectivity_coverage_check",
        capture_coverage_check,
    )
    not_applicable = AnalysisNotApplicable(
        mode="not_applicable", reason="Other electrical stages are outside this replay fixture."
    )
    contract = ElectricalAnalysisContract(
        project_id="synthetic",
        ngspice_version="47.0",
        grounding=not_applicable,
        pin_connectivity=_requirement(),
        power=not_applicable,
        high_frequency=not_applicable,
    )
    observed = _native_connector_netlist()

    checks = electrical_netlist_contract_replay.retained_post_pcb_netlist_checks(
        tmp_path,
        _config(),
        contract,
        observed,
        netlist_sha256=_NETLIST_SHA256,
        project_manifest_sha256=_MANIFEST_SHA256,
    )

    assert len(calls) == 1
    assert calls[0][0][0] == tmp_path
    retained_coverage = next(
        check for check in checks if check.id == "pin-connectivity/connector-coverage"
    )
    assert retained_coverage is coverage_check
    assert retained_coverage.status == "FAIL"
    assert "J1.3 is uncovered" in retained_coverage.detail
