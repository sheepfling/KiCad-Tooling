"""Source-bound authored product variant, hierarchy, and harness review parity."""

from __future__ import annotations

from pathlib import Path
from types import MappingProxyType

import pytest

from kicad_tooling.hwrepo import product, product_harness_observations, product_visual
from kicad_tooling.hwrepo.contracts import read_model, write_model
from kicad_tooling.hwrepo.discovery import ProjectRegistrySnapshot
from kicad_tooling.hwrepo.evidence import digest
from kicad_tooling.hwrepo.product_catalog_inputs import ProductCatalogInputs
from kicad_tooling.hwrepo.product_harness_observation_models import (
    ProductHarnessEndpointObservation,
    ProductHarnessProjectEvidence,
)
from kicad_tooling.hwrepo.product_models import (
    ConnectionKind,
    Evidence,
    EvidenceKind,
    ProductRecord,
)
from kicad_tooling.hwrepo.product_repository_models import ProductRepository
from kicad_tooling.hwrepo.product_source_inputs import (
    ProductIndexDocument,
    read_product_index_document,
    read_product_source,
)
from kicad_tooling.hwrepo.product_visual import build_product_visual
from kicad_tooling.hwrepo.product_visual_html import render_product_visual
from kicad_tooling.hwrepo.product_visual_models import ProductVisualReport
from kicad_tooling.hwrepo.project_configuration_sources import ProjectConfigurationSelection
from tests.mcp_parity_support import parity_workspace

pytestmark = pytest.mark.template_checkout
PRODUCT = "status-indicator-system"
SOURCE = Path("examples/products/status-indicator-system/product.json")
UNO = "arduino-uno-status-led"


def test_standard_variant_renders_source_bound_hierarchy_and_harness(tmp_path: Path) -> None:
    root, _, _ = parity_workspace(tmp_path)
    report = build_product_visual(root, PRODUCT, "STANDARD", Path("build/product-visual/standard"))
    assert isinstance(report.source_hashes, MappingProxyType)
    assert isinstance(report.artifacts_sha256, MappingProxyType)
    assert all(isinstance(project.source_hashes, MappingProxyType) for project in report.projects)
    assert report.status == "CURRENT"
    assert not report.build_authorized and not report.observed_wiring
    assert report.product_sha256 == digest(root / SOURCE)
    assert report.system_projection and report.harness_projection
    assert report.harnesses[0].harness_id == "H-STATUS"
    assert report.harnesses[0].electrical_connection_ids == ("C-RETURN", "C-SIGNAL")
    assert {item.path for item in report.instances} >= {"", "UNO", "UNO.J1", "PI", "CABLE", "ENC"}
    assert len(report.projects) >= 2
    assert all(item.status == "CURRENT" and item.source_hashes for item in report.projects)
    assert all(item.config_path in report.source_hashes for item in report.projects)
    assert all(item.origin == "AUTHORED" for item in report.relations)
    output = Path(report.output_directory)
    html = (output / "index.html").read_text(encoding="utf-8")
    assert "Relationship arrows remain authored product claims" in html
    assert "Trace authored electrical relationships" in html
    assert '<select id="trace-start">' in html
    assert 'data-harness-id="H-STATUS"' in html
    assert "traceHarnesses.filter(row=>row.dataset.harnessId===edge.harness)" in html
    assert "Branches are retained" in html
    assert "if(edge.kind!=='electrical'||edge.population==='OMITTED')return;" in html
    assert "NO_RECEIPT" in html and "EXTERNAL" in html
    assert "T-UNO-SIGNAL" in html and "iface-arduino-uno-r3-d13-status-v1" in html
    assert 'href="system.json"' in html and 'href="harness-schedule.json"' in html
    assert (output / "product.json").read_bytes() == (root / SOURCE).read_bytes()
    assert read_model(output / "product-visual.json", ProductVisualReport) == report
    assert all(digest(output / name) == sha for name, sha in report.artifacts_sha256.items())


def test_visual_export_uses_its_captured_product_index(
    monkeypatch: pytest.MonkeyPatch, tmp_path: Path
) -> None:
    root, _, _ = parity_workspace(tmp_path)
    original_load_repository = product_visual.load_repository
    captured: list[ProductIndexDocument] = []
    captured_catalogs: list[ProductCatalogInputs] = []
    captured_configurations: list[ProjectConfigurationSelection] = []

    def capture_repository(
        repository_root: Path,
        selected_project_ids: tuple[str, ...] | None = None,
        *,
        registry_snapshot: ProjectRegistrySnapshot | None = None,
        product_index_document: ProductIndexDocument | None = None,
        catalog_inputs: ProductCatalogInputs | None = None,
        related_project_configuration_selection: ProjectConfigurationSelection | None = None,
    ) -> ProductRepository:
        if (
            registry_snapshot is None
            or product_index_document is None
            or catalog_inputs is None
            or related_project_configuration_selection is None
        ):
            raise AssertionError("product visualization omitted a captured source input")
        captured.append(product_index_document)
        captured_catalogs.append(catalog_inputs)
        captured_configurations.append(related_project_configuration_selection)
        return original_load_repository(
            repository_root,
            selected_project_ids,
            registry_snapshot=registry_snapshot,
            product_index_document=product_index_document,
            catalog_inputs=catalog_inputs,
            related_project_configuration_selection=related_project_configuration_selection,
        )

    monkeypatch.setattr(product_visual, "load_repository", capture_repository)
    report = product_visual.build_product_visual(
        root, PRODUCT, "STANDARD", Path("build/product-visual/captured-index")
    )

    assert len(captured) == 1
    document = captured[0]
    assert len(captured_catalogs) == 1
    catalogs = captured_catalogs[0]
    configurations = captured_configurations[0]
    assert report.source_hashes[document.source.path] == document.source.sha256
    assert digest(Path(report.output_directory) / "product-index.json") == document.source.sha256
    assert report.source_hashes[catalogs.parts.source.path] == catalogs.parts.source.sha256
    assert (
        report.source_hashes[catalogs.interfaces.source.path] == catalogs.interfaces.source.sha256
    )
    assert report.parts_catalog_sha256 == catalogs.parts.source.sha256
    assert catalogs.parts.content is not None
    assert (
        Path(report.output_directory) / "parts-catalog.json"
    ).read_bytes() == catalogs.parts.content
    for identity in report.projects:
        sources = configurations.project(identity.project_id)
        assert sources is not None
        assert identity.config_path == sources.config_document.test_contract.source.path
        assert identity.config_sha256 == sources.config_document.test_contract.source.sha256
        assert report.source_hashes[identity.config_path] == identity.config_sha256
        assert all(report.source_hashes[path] == sha for path, sha in sources.source_hashes.items())


def test_visual_export_reuses_one_project_configuration_capture(
    monkeypatch: pytest.MonkeyPatch, tmp_path: Path
) -> None:
    root, _, _ = parity_workspace(tmp_path)
    original_load_repository = product_visual.load_repository
    original_capture_configuration = product_visual.capture_project_configuration_selection
    captured: list[ProjectConfigurationSelection] = []
    configuration_captures: list[ProjectConfigurationSelection] = []

    def reject_configuration_reread(*_args: object, **_kwargs: object) -> object:
        raise AssertionError("product view reopened a project configuration")

    def capture_configuration(*args: object, **kwargs: object) -> ProjectConfigurationSelection:
        selection = original_capture_configuration(*args, **kwargs)
        configuration_captures.append(selection)
        return selection

    def capture_repository(
        repository_root: Path,
        selected_project_ids: tuple[str, ...] | None = None,
        *,
        registry_snapshot: ProjectRegistrySnapshot | None = None,
        product_index_document: ProductIndexDocument | None = None,
        catalog_inputs: ProductCatalogInputs | None = None,
        related_project_configuration_selection: ProjectConfigurationSelection | None = None,
    ) -> ProductRepository:
        if related_project_configuration_selection is None:
            raise AssertionError("product visualization omitted related project captures")
        captured.append(related_project_configuration_selection)
        return original_load_repository(
            repository_root,
            selected_project_ids,
            registry_snapshot=registry_snapshot,
            product_index_document=product_index_document,
            catalog_inputs=catalog_inputs,
            related_project_configuration_selection=related_project_configuration_selection,
        )

    monkeypatch.setattr(product_visual, "load_repository", capture_repository)
    monkeypatch.setattr(
        product_visual, "capture_project_configuration_selection", capture_configuration
    )
    monkeypatch.setattr(
        product, "capture_project_configuration_selection", reject_configuration_reread
    )
    monkeypatch.setattr(
        product_harness_observations,
        "selected_config",
        reject_configuration_reread,
    )
    report = build_product_visual(root, PRODUCT, "STANDARD")

    assert len(captured) == 1
    assert len(configuration_captures) == 1
    selection = captured[0]
    assert selection.registry is configuration_captures[0].registry
    assert all(item.status == "CURRENT" for item in report.projects)
    assert all(selection.project(item.project_id) is not None for item in report.projects)


def test_catalog_change_during_export_invalidates_the_captured_product_view(
    monkeypatch: pytest.MonkeyPatch, tmp_path: Path
) -> None:
    root, _, _ = parity_workspace(tmp_path)
    snapshot = product_visual.load_registry_snapshot(root)
    interface_path = root / snapshot.registry.catalogs.interfaces
    original_render = product_visual.render_product_visual

    def render_then_change(report: ProductVisualReport, repository_root: Path) -> str:
        rendered = original_render(report, repository_root)
        interface_path.write_bytes(interface_path.read_bytes() + b"\n")
        return rendered

    monkeypatch.setattr(product_visual, "render_product_visual", render_then_change)

    target = Path("build/product-visual/catalog-changed")
    with pytest.raises(ValueError, match="Interface catalog source changed during operation"):
        product_visual.build_product_visual(root, PRODUCT, "STANDARD", target)

    assert not (root / target).exists()
    assert not tuple((root / target).parent.glob(f".{target.name}.*"))


@pytest.mark.parametrize("support_kind", ["evidence", "drawing"])
def test_supporting_file_change_during_export_invalidates_the_captured_product_view(
    support_kind: str,
    monkeypatch: pytest.MonkeyPatch,
    tmp_path: Path,
) -> None:
    root, _, _ = parity_workspace(tmp_path)
    registry = product_visual.load_registry_snapshot(root)
    layout = registry.discovery.repository_configuration.value.layout
    index_document = read_product_index_document(root, layout.products)
    entry = next(item for item in index_document.value.products if item.id == PRODUCT)
    product_path = root / entry.path
    source, _ = read_product_source(product_path, entry.path)
    product = source.record

    if support_kind == "evidence":
        support_relative_path = "examples/products/status-indicator-system/docs/test-evidence.txt"
        support_path = root / support_relative_path
        support_path.parent.mkdir(parents=True, exist_ok=True)
        support_path.write_text("synthetic evidence\n", encoding="utf-8")
        evidence = Evidence(
            id="EV-ROUTE-TEST",
            kind=EvidenceKind.TEST_REPORT,
            path=support_relative_path,
            sha256=digest(support_path),
            claims=(),
        )
        write_model(
            product_path, product.model_copy(update={"evidence": (*product.evidence, evidence)})
        )
    else:
        support_relative_path = product.mechanical[0].drawing
        support_path = root / support_relative_path

    original_render = product_visual.render_product_visual

    def render_then_change(report: ProductVisualReport, repository_root: Path) -> str:
        rendered = original_render(report, repository_root)
        support_path.write_bytes(support_path.read_bytes() + b"\nchanged during export\n")
        return rendered

    monkeypatch.setattr(product_visual, "render_product_visual", render_then_change)
    target = Path(f"build/product-visual/{support_kind}-changed")
    with pytest.raises(ValueError, match="Product supporting files changed during operation"):
        build_product_visual(root, PRODUCT, "STANDARD", target)

    assert not (root / target).exists()
    assert not tuple((root / target).parent.glob(f".{target.name}.*"))


@pytest.mark.parametrize(
    ("variant", "omitted_path", "omitted_relation"),
    [("UNO_ONLY", "PI", "C-STATUS-ROLE"), ("OPEN_FRAME", "ENC", "C-MOUNT")],
)
def test_variant_omissions_remain_visible(
    tmp_path: Path, variant: str, omitted_path: str, omitted_relation: str
) -> None:
    root, _, _ = parity_workspace(tmp_path)
    report = build_product_visual(root, PRODUCT, variant)
    assert (
        next(item for item in report.instances if item.path == omitted_path).population == "OMITTED"
    )
    assert (
        next(item for item in report.relations if item.id == omitted_relation).population
        == "OMITTED"
    )
    assert any(item.population == "INCLUDED" for item in report.relations)
    html = (Path(report.output_directory) / "index.html").read_text(encoding="utf-8")
    assert "OMITTED" in html and omitted_path in html
    assert f'id="relation-{omitted_relation}"' in html
    assert 'data-population="OMITTED"' in html


def test_electrical_trace_retains_branches_and_excludes_other_relation_kinds(
    tmp_path: Path,
) -> None:
    root, _, _ = parity_workspace(tmp_path)
    path = root / SOURCE
    product = read_model(path, ProductRecord)
    branch = next(item for item in product.connections if item.id == "C-STATUS-ROLE").model_copy(
        update={
            "id": "C-SIGNAL-BRANCH",
            "kind": ConnectionKind.ELECTRICAL,
            "harness": None,
        }
    )
    write_model(path, product.model_copy(update={"connections": (*product.connections, branch)}))

    report = build_product_visual(root, PRODUCT, "STANDARD")
    html = (Path(report.output_directory) / "index.html").read_text(encoding="utf-8")

    assert 'data-connection-id="C-SIGNAL"' in html
    assert 'data-connection-id="C-SIGNAL-BRANCH"' in html
    assert 'data-connection-id="C-STATUS-ROLE"' in html
    assert 'data-kind="functional"' in html
    assert "Branches are retained" in html


def test_broken_terminal_keeps_authored_relation_and_omits_projections(tmp_path: Path) -> None:
    root, _, _ = parity_workspace(tmp_path)
    path = root / SOURCE
    product = read_model(path, ProductRecord)
    bad = product.connections[0].model_copy(update={"to_terminal": "MISSING-TERMINAL"})
    write_model(path, product.model_copy(update={"connections": (bad, *product.connections[1:])}))
    report = build_product_visual(root, PRODUCT, "STANDARD")
    assert report.status == "REVIEW"
    relation = next(item for item in report.relations if item.id == bad.id)
    assert relation.population == "UNRESOLVED"
    assert relation.to_endpoint.status == "MISSING"
    assert any("ENDPOINT_REF" in issue for issue in report.issues)
    assert not report.system_projection and not report.harness_projection
    output = Path(report.output_directory)
    assert not (output / "system.json").exists()
    assert "MISSING-TERMINAL" in (output / "index.html").read_text(encoding="utf-8")


def test_unknown_part_stays_in_hierarchy_as_unresolved(tmp_path: Path) -> None:
    root, _, _ = parity_workspace(tmp_path)
    path = root / SOURCE
    product = read_model(path, ProductRecord)
    built = product.assemblies[1]
    bad_member = built.members[0].model_copy(update={"item": "unknown-catalog-part"})
    bad_assembly = built.model_copy(update={"members": (bad_member, *built.members[1:])})
    write_model(
        path,
        product.model_copy(
            update={"assemblies": (product.assemblies[0], bad_assembly, *product.assemblies[2:])}
        ),
    )
    report = build_product_visual(root, PRODUCT, "STANDARD")
    item = next(item for item in report.instances if item.path == "UNO.J1")
    assert item.item == "unknown-catalog-part" and item.kind == "UNRESOLVED"
    assert report.status == "REVIEW" and not report.system_projection
    assert any("PART_REF" in issue for issue in report.issues)


def test_broken_cross_project_binding_is_visible(tmp_path: Path) -> None:
    root, _, _ = parity_workspace(tmp_path)
    path = root / SOURCE
    product = read_model(path, ProductRecord)
    assembly = product.assemblies[1].model_copy(update={"project_id": "missing-board"})
    write_model(
        path,
        product.model_copy(
            update={"assemblies": (product.assemblies[0], assembly, *product.assemblies[2:])}
        ),
    )
    report = build_product_visual(root, PRODUCT, "STANDARD")
    missing = next(item for item in report.projects if item.project_id == "missing-board")
    assert missing.status == "MISSING"
    assert report.status == "REVIEW"
    assert any("PROJECT_REF" in issue for issue in report.issues)
    assert "missing-board" in (Path(report.output_directory) / "index.html").read_text()


def test_observed_endpoint_page_links_exact_project_receipts(tmp_path: Path) -> None:
    project = "arduino-uno-status-led"
    report = ProductVisualReport(
        product_id=PRODUCT,
        product_revision="A",
        variant_id="STANDARD",
        variant_revision="A",
        status="CURRENT",
        product_path=SOURCE.as_posix(),
        product_sha256="a" * 64,
        source_hashes={},
        projects=(),
        harness_board_evidence=(
            ProductHarnessProjectEvidence(
                project_id=project,
                status="CURRENT",
                electrical_report_path="build/electrical/uno/electrical.json",
                electrical_report_sha256="b" * 64,
                pcb_snapshot_path="build/electrical/uno/pcb-connectivity/snapshot.json",
                pcb_snapshot_sha256="c" * 64,
                native_command_sha256="d" * 64,
                probe_sha256="e" * 64,
                analysis_status="PASS",
            ),
        ),
        harness_endpoint_observations=(
            ProductHarnessEndpointObservation(
                harness_id="H-STATUS",
                connection_id="C-SIGNAL",
                endpoint="from",
                terminal_id="T-UNO-SIGNAL",
                instance="UNO.J1",
                pin="1",
                project_id=project,
                board_reference="J1",
                pad_reference="J1.1",
                net="D13",
                snapshot_sha256="c" * 64,
                status="OBSERVED",
            ),
        ),
        observation_status="CURRENT",
        observed_board_endpoints=True,
        instances=(),
        relations=(),
        system_projection=False,
        harness_projection=False,
        output_directory=str(tmp_path / "build/product-visual/view"),
    )

    html = render_product_visual(report, tmp_path)
    assert "arduino-uno-status-led :: D13" in html
    assert 'href="../../electrical/uno/electrical.json"' in html
    assert 'href="../../electrical/uno/pcb-connectivity/snapshot.json"' in html
