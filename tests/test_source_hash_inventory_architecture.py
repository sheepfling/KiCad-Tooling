"""Keep repository source inventories typed across evidence and review routes."""

from __future__ import annotations

import ast
import json
from collections.abc import MutableMapping
from pathlib import Path
from types import MappingProxyType
from typing import get_type_hints

import pytest

from kicad_tooling.hwrepo import (
    cross_probe_schematic,
    design_lint_stm32_coverage,
    electrical_report_models,
    electrical_simulation_evaluation,
    electrical_simulation_models,
    electrical_view_evidence,
    evidence,
    findings_view,
    findings_view_mapping,
    findings_view_native,
    findings_view_sheets,
    import_review,
    import_review_models,
    native_netlist_evidence,
    native_summary_binding,
    parts_workflow,
    pcb_variant_population_capture,
    product_visual,
    project_source_hashes,
    repository,
    review_overview_evidence,
    review_overview_result,
    schematic_geometry_source,
    schematic_source_tree,
    verification_history_evidence,
    verification_receipts,
)
from kicad_tooling.hwrepo.diagnostics_models import DiagnosticReport
from kicad_tooling.hwrepo.model_primitives import Digest, RepositoryPath
from kicad_tooling.hwrepo.project_configuration_sources import ProjectConfigurationSources
from kicad_tooling.hwrepo.project_models import ProjectImportReport
from kicad_tooling.hwrepo.purchasing_models import PurchasingReport
from kicad_tooling.hwrepo.schematic_geometry_models import VerifiedSchematicSourceTree
from kicad_tooling.hwrepo.source_state_models import (
    CurrentProjectSourceIdentity,
    PathDigestInventory,
    SerializedPathDigestInventory,
    SourceHashInventory,
)
from kicad_tooling.hwrepo.stm32_pin_map_models import (
    Stm32PinMapCoverageResolution,
)
from kicad_tooling.hwrepo.supplier_analysis_models import SupplierAnalysisReport

pytestmark = [pytest.mark.architecture, pytest.mark.evidence_lint]

_ROOT = Path(__file__).parents[1]
_FUNCTIONS = {
    "native_summary_binding.py": native_summary_binding.validate_native_summary_binding,
    "native_netlist_evidence.py": native_netlist_evidence.read_bound_native_netlist,
    "schematic_geometry_source.py": schematic_geometry_source.source_tree_sha256,
    "schematic_source_tree.py": schematic_source_tree.verified_schematic_sources,
    "cross_probe_schematic.py": cross_probe_schematic.schematic_drawing_bindings,
    "findings_view.py": findings_view._lint_snapshot,  # pyright: ignore[reportPrivateUsage]
    "findings_view_mapping.py": findings_view_mapping.design_lint_finding,
    "findings_view_mapping.py:erc": findings_view_mapping.erc_finding,
    "findings_view_native.py": findings_view_native.native_findings,
    "findings_view_sheets.py:root": findings_view_sheets._bind_single_root_drawing,  # pyright: ignore[reportPrivateUsage]
    "findings_view_sheets.py": findings_view_sheets.bind_schematic_drawings,
    "review_overview_result.py": review_overview_result.receipt_result,
    "project_source_hashes.py": project_source_hashes.compare_source_inventory_freshness,
    "pcb_variant_population_capture.py": pcb_variant_population_capture.capture_variant_population,
    "verification_history_evidence.py": verification_history_evidence.load_snapshot,
}


def test_native_and_schematic_inventory_handoffs_use_the_shared_type() -> None:
    package = _ROOT / "kicad_tooling/hwrepo"
    for name, function in _FUNCTIONS.items():
        filename = name.split(":", maxsplit=1)[0]
        path = package / filename
        tree = ast.parse(path.read_text(encoding="utf-8"), filename=path.as_posix())
        owner_module = (
            "project_configuration_sources"
            if filename == "native_netlist_evidence.py"
            else "source_state_models"
        )
        owner_type = (
            "ProjectConfigurationSources"
            if filename == "native_netlist_evidence.py"
            else "CurrentProjectSourceIdentity"
            if filename == "verification_history_evidence.py"
            else "SourceHashInventory"
        )
        assert any(
            isinstance(node, ast.ImportFrom)
            and node.module == owner_module
            and any(alias.name == owner_type for alias in node.names)
            for node in tree.body
        ), f"{filename} must import its shared project-source contract owner"
        parameter = (
            "expected"
            if filename in {"review_overview_evidence.py", "project_source_hashes.py"}
            else "source_identity"
            if filename == "verification_history_evidence.py"
            else "expected_source_hashes"
            if filename == "pcb_variant_population_capture.py"
            else "configuration_sources"
            if filename == "native_netlist_evidence.py"
            else "source_hashes"
        )
        expected_type = (
            SourceHashInventory | None
            if filename == "review_overview_result.py"
            else ProjectConfigurationSources
            if filename == "native_netlist_evidence.py"
            else CurrentProjectSourceIdentity
            if filename == "verification_history_evidence.py"
            else SourceHashInventory
        )
        assert get_type_hints(function, include_extras=True)[parameter] == expected_type


def test_project_inventory_producers_and_review_context_use_shared_type() -> None:
    assert (
        get_type_hints(schematic_source_tree.verified_schematic_sources, include_extras=True)[
            "return"
        ]
        == VerifiedSchematicSourceTree
    )
    assert (
        get_type_hints(project_source_hashes.hash_project_sources, include_extras=True)["return"]
        == SourceHashInventory
    )
    assert (
        get_type_hints(evidence.committed_hashes, include_extras=True)["return"]
        == SourceHashInventory
    )
    assert (
        get_type_hints(repository.checkout_input_hashes, include_extras=True)["return"]
        == SourceHashInventory
    )
    assert (
        get_type_hints(review_overview_evidence.ReviewContext, include_extras=True)["source_hashes"]
        == SourceHashInventory
    )
    assert (
        get_type_hints(
            design_lint_stm32_coverage.resolve_stm32_pin_map_coverage,
            include_extras=True,
        )["return"]
        == Stm32PinMapCoverageResolution
    )
    assert (
        get_type_hints(
            product_visual._project_identities,  # pyright: ignore[reportPrivateUsage]
            include_extras=True,
        )["source_hashes"]
        == MutableMapping[RepositoryPath, Digest]
    )
    assert (
        get_type_hints(electrical_view_evidence.ElectricalViewEvidence, include_extras=True)[
            "current_source_sha256"
        ]
        == SourceHashInventory | None
    )
    assert (
        get_type_hints(import_review._repository_inputs, include_extras=True)["return"]
        == SourceHashInventory
    )
    report_fields = get_type_hints(import_review_models.ImportReviewReport, include_extras=True)
    assert report_fields["repository_inputs_sha256"] == SerializedPathDigestInventory
    assert report_fields["artifacts_sha256"] == SerializedPathDigestInventory


def test_import_review_hash_inventories_are_frozen_and_serialized_as_maps() -> None:
    source_hashes = {"catalog/toolchains.json": "a" * 64}
    artifact_hashes = {"index.html": "b" * 64}
    report = import_review_models.ImportReviewReport(
        status="PREVIEW_CLEAR",
        project_id="sample",
        source_project="/incoming/sample.kicad_pro",
        toolchain_id="kicad-10",
        preview=ProjectImportReport(
            status="PASS",
            directory="projects/sample",
            source_project="/incoming/sample.kicad_pro",
            dry_run=True,
        ),
        diagnosis=DiagnosticReport(
            project_id="sample",
            scope="import",
            status="PASS",
            findings=(),
            next_command="kicad-team verify",
        ),
        output_directory="build/import-review/sample",
        repository_inputs_sha256=source_hashes,
        artifacts_sha256=artifact_hashes,
    )

    source_hashes["catalog/toolchains.json"] = "c" * 64
    artifact_hashes["index.html"] = "d" * 64
    assert isinstance(report.repository_inputs_sha256, MappingProxyType)
    assert isinstance(report.artifacts_sha256, MappingProxyType)
    assert report.repository_inputs_sha256["catalog/toolchains.json"] == "a" * 64
    assert report.artifacts_sha256["index.html"] == "b" * 64
    with pytest.raises(TypeError):
        report.repository_inputs_sha256["catalog/toolchains.json"] = "e" * 64  # type: ignore[index]
    with pytest.raises(TypeError):
        report.artifacts_sha256["index.html"] = "f" * 64  # type: ignore[index]
    dumped = report.model_dump(mode="json")
    assert dumped["repository_inputs_sha256"] == {"catalog/toolchains.json": "a" * 64}
    assert dumped["artifacts_sha256"] == {"index.html": "b" * 64}

    def defaulted_report() -> import_review_models.ImportReviewReport:
        return import_review_models.ImportReviewReport(
            status="PREVIEW_CLEAR",
            project_id="sample",
            source_project="/incoming/sample.kicad_pro",
            toolchain_id="kicad-10",
            preview=report.preview,
            diagnosis=report.diagnosis,
            output_directory="build/import-review/sample",
        )

    first_default, second_default = defaulted_report(), defaulted_report()
    assert first_default.repository_inputs_sha256 == second_default.repository_inputs_sha256 == {}
    assert first_default.artifacts_sha256 == second_default.artifacts_sha256 == {}
    assert first_default.repository_inputs_sha256 is not second_default.repository_inputs_sha256
    assert first_default.artifacts_sha256 is not second_default.artifacts_sha256


def test_import_review_captures_repository_inputs_as_a_frozen_inventory(
    tmp_path: Path,
) -> None:
    catalog = tmp_path / "catalog"
    catalog.mkdir()
    discovery = {
        "schema_version": "1",
        "catalogs": {
            "parts": "catalog/parts.json",
            "interfaces": "catalog/interfaces.json",
            "libraries": "catalog/libraries.json",
            "toolchains": "catalog/toolchains.json",
            "release_policies": "catalog/release-policies.json",
        },
        "project_roots": ["projects"],
    }
    (catalog / "projects.json").write_text(json.dumps(discovery), encoding="utf-8")
    toolchains = catalog / "toolchains.json"
    toolchains.write_text("{}", encoding="utf-8")

    captured = import_review._repository_inputs(tmp_path)  # pyright: ignore[reportPrivateUsage]

    assert isinstance(captured, MappingProxyType)
    assert dict(captured) == {
        "catalog/projects.json": evidence.digest(catalog / "projects.json"),
        "catalog/toolchains.json": evidence.digest(toolchains),
    }
    with pytest.raises(TypeError):
        captured["catalog/toolchains.json"] = "f" * 64  # type: ignore[index]


def test_project_inventory_producers_freeze_the_shared_source_map() -> None:
    package = _ROOT / "kicad_tooling/hwrepo"
    path = package / "project_source_hashes.py"
    tree = ast.parse(path.read_text(encoding="utf-8"), filename=path.as_posix())
    assert any(
        isinstance(node, ast.ImportFrom)
        and node.module == "source_state_models"
        and any(alias.name == "freeze_path_digest_inventory" for alias in node.names)
        for node in tree.body
    )
    hash_function = next(
        node
        for node in tree.body
        if isinstance(node, ast.FunctionDef) and node.name == "hash_project_sources"
    )
    assert any(
        isinstance(node, ast.Call)
        and isinstance(node.func, ast.Name)
        and node.func.id == "freeze_path_digest_inventory"
        for node in ast.walk(hash_function)
    )
    inventory_input = next(
        node
        for node in tree.body
        if isinstance(node, ast.ClassDef) and node.name == "ProjectSourceInventoryInput"
    )
    post_init = next(
        node
        for node in inventory_input.body
        if isinstance(node, ast.FunctionDef) and node.name == "__post_init__"
    )
    assert any(
        isinstance(node, ast.Call)
        and isinstance(node.func, ast.Name)
        and node.func.id == "freeze_path_digest_inventory"
        for node in ast.walk(post_init)
    )

    review_path = package / "import_review.py"
    review_tree = ast.parse(
        review_path.read_text(encoding="utf-8"), filename=review_path.as_posix()
    )
    for function_name in ("_repository_inputs", "build_import_review"):
        function = next(
            node
            for node in review_tree.body
            if isinstance(node, ast.FunctionDef) and node.name == function_name
        )
        assert any(
            isinstance(node, ast.Call)
            and isinstance(node.func, ast.Name)
            and node.func.id == "freeze_path_digest_inventory"
            for node in ast.walk(function)
        ), function_name


def test_parts_policy_hashes_use_the_shared_serialized_path_digest_contract() -> None:
    assert (
        get_type_hints(parts_workflow.input_hashes, include_extras=True)["return"]
        == PathDigestInventory
    )
    assert (
        get_type_hints(PurchasingReport, include_extras=True)["input_hashes"]
        == SerializedPathDigestInventory
    )
    assert (
        get_type_hints(PurchasingReport, include_extras=True)["source_hashes"]
        == SerializedPathDigestInventory
    )
    assert (
        get_type_hints(SupplierAnalysisReport, include_extras=True)["parts_input_hashes"]
        == SerializedPathDigestInventory
    )
    assert (
        get_type_hints(SupplierAnalysisReport, include_extras=True)["parts_source_hashes"]
        == SerializedPathDigestInventory
    )


def test_electrical_simulation_source_indexes_use_the_serialized_shared_contract() -> None:
    shared_type = SerializedPathDigestInventory
    assert (
        get_type_hints(electrical_simulation_models.SimulationModel, include_extras=True)[
            "model_sha256"
        ]
        == shared_type
    )
    assert (
        get_type_hints(electrical_simulation_models.SimulationModel, include_extras=True)[
            "source_sha256"
        ]
        == shared_type
    )
    assert (
        get_type_hints(
            electrical_simulation_evaluation.ElectricalSimulationEvaluationRequest,
            include_extras=True,
        )["source_sha256"]
        == shared_type
    )
    assert (
        get_type_hints(electrical_report_models.ElectricalInputInventory, include_extras=True)[
            "source_sha256"
        ]
        == shared_type
    )
    assert (
        get_type_hints(electrical_report_models.ElectricalInputInventory, include_extras=True)[
            "model_sha256"
        ]
        == shared_type
    )


def test_verification_receipts_use_the_shared_serialized_hash_contract() -> None:
    fields = get_type_hints(verification_receipts.VerificationOutputManifest, include_extras=True)
    assert fields["source_hashes"] == SerializedPathDigestInventory
    assert fields["artifacts"] == tuple[verification_receipts.VerificationArtifact, ...]
    assert (
        get_type_hints(
            verification_receipts.save_verification_output_manifest,
            include_extras=True,
        )["start_hashes"]
        == SourceHashInventory
    )
