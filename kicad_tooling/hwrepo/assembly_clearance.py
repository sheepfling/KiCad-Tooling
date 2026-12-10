"""Source-bound board clearance to a project-authored enclosure free-space box."""

from __future__ import annotations

import hashlib
import shutil
import tempfile
from dataclasses import dataclass
from pathlib import Path
from uuid import uuid4

from .assembly_clearance_geometry import measure_free_space_box
from .assembly_clearance_html import render_assembly_clearance
from .assembly_clearance_models import AssemblyClearanceContract, AssemblyClearanceReport
from .assembly_mesh_surfaces import compare_mesh_surfaces
from .assembly_review import (
    AssemblyContractCapture,
    build_assembly_review,
    capture_assembly_contract,
)
from .assembly_review_models import AssemblyReviewReport
from .assembly_solid_containment import assess_solid_containment
from .contract_coach import receipt_directory_path
from .contracts import model_json_bytes, parse_model_text, repo_path
from .evidence import digest
from .project_configuration_sources import (
    ProjectConfigurationSources,
    capture_project_configuration_by_id,
)
from .project_source_hashes import hash_project_sources as hashes
from .source_bound_receipt_publication import (
    StagedReceiptDirectory,
    staged_source_bound_receipt_from_factory,
)
from .source_state_models import SourceHashInventory, freeze_path_digest_inventory
from .three_d_glb import mesh_geometry, mesh_triangles


@dataclass(frozen=True, slots=True)
class AssemblyClearanceFreshnessEvidence:
    """Captured project, contract, and nested receipt identities for clearance export."""

    root: Path
    project_id: str
    configuration: ProjectConfigurationSources
    source_hashes: SourceHashInventory
    board_receipt_path: Path
    board_receipt_sha256: str
    placement_contract: AssemblyContractCapture
    clearance_contract: AssemblyContractCapture
    enclosure_path: Path
    assembly_review: AssemblyReviewReport
    report: AssemblyClearanceReport
    publication: StagedReceiptDirectory

    def verify(self) -> None:
        """Recheck captured inputs and every nested and top-level staged artifact."""
        if (
            self.configuration.project.id != self.project_id
            or self.report.project_id != self.project_id
            or self.assembly_review.project_id != self.project_id
        ):
            raise ValueError("Clearance receipt belongs to another project")
        self.configuration.require_current(
            self.root,
            label="Assembly clearance configuration",
        )
        if hashes(self.root, self.configuration.config.source_roots) != self.source_hashes:
            raise ValueError("Project source changed during clearance review")
        if (
            digest(self.placement_contract.path) != self.placement_contract.sha256
            or digest(self.clearance_contract.path) != self.clearance_contract.sha256
        ):
            raise ValueError("Placement or clearance contract changed during review")
        if digest(self.board_receipt_path) != self.board_receipt_sha256:
            raise ValueError("Selected board 3D receipt changed during clearance export")
        if self.assembly_review.enclosure_sha256 is None:
            if self.enclosure_path.exists():
                raise ValueError("Declared enclosure GLB appeared during clearance export")
        elif digest(self.enclosure_path) != self.assembly_review.enclosure_sha256:
            raise ValueError("Enclosure GLB changed during clearance export")

        output = self.publication.output_directory
        stage = self.publication.staging_directory
        if self.report.output_directory != str(output):
            raise ValueError("Clearance report does not name its final receipt directory")
        expected_review_path = (
            (output / "assembly/assembly-review.json").relative_to(self.root).as_posix()
        )
        if self.report.assembly_review != expected_review_path:
            raise ValueError("Clearance report does not name its final nested assembly receipt")
        expected_top_level = {"assembly", "index.html", "assembly-clearance.json"}
        top_level = {path.name: path for path in stage.iterdir()}
        if set(top_level) != expected_top_level or any(
            path.is_symlink() for path in top_level.values()
        ):
            raise ValueError("Clearance staged receipt has an unexpected artifact inventory")

        staged_assembly = stage / "assembly"
        expected_assembly_names = {*self.assembly_review.artifacts_sha256, "assembly-review.json"}
        assembly_files = {path.name: path for path in staged_assembly.iterdir()}
        if set(assembly_files) != expected_assembly_names or any(
            path.is_symlink() for path in assembly_files.values()
        ):
            raise ValueError("Nested assembly staged receipt has an unexpected artifact inventory")
        for name, expected_sha256 in self.assembly_review.artifacts_sha256.items():
            if digest(staged_assembly / name) != expected_sha256:
                raise ValueError(
                    f"Nested assembly artifact changed during clearance export: {name}"
                )

        assembly_bytes = model_json_bytes(self.assembly_review)
        if (staged_assembly / "assembly-review.json").read_bytes() != assembly_bytes:
            raise ValueError("Nested assembly report differs from the captured review")
        if hashlib.sha256(assembly_bytes).hexdigest() != self.report.assembly_review_sha256:
            raise ValueError("Clearance report has another nested assembly report identity")
        if self.assembly_review.source_hashes != self.source_hashes:
            raise ValueError("Nested assembly review uses another project source")
        if (
            self.report.source_hashes != self.source_hashes
            or self.report.placement_contract != self.placement_contract.repository_path
            or self.report.placement_contract_sha256 != self.placement_contract.sha256
            or self.report.clearance_contract != self.clearance_contract.repository_path
            or self.report.clearance_contract_sha256 != self.clearance_contract.sha256
            or self.assembly_review.placement_contract != self.placement_contract.repository_path
            or self.assembly_review.placement_contract_sha256 != self.placement_contract.sha256
            or self.report.board_glb_sha256 != self.assembly_review.board_glb_sha256
            or self.report.enclosure_glb_sha256 != self.assembly_review.enclosure_sha256
        ):
            raise ValueError("Clearance report does not match its captured source identities")

        index_bytes = render_assembly_clearance(self.report).encode("utf-8")
        if (stage / "index.html").read_bytes() != index_bytes:
            raise ValueError("Clearance staged page differs from the captured report")
        if digest(stage / "index.html") != self.report.artifacts_sha256.get("index.html"):
            raise ValueError("Clearance staged page hash differs from its report")
        if (stage / "assembly-clearance.json").read_bytes() != model_json_bytes(self.report):
            raise ValueError("Clearance staged report differs from the captured result")


def build_assembly_clearance(
    root: Path,
    project_id: str,
    board_receipt: Path,
    placement_contract: Path,
    clearance_contract: Path,
    output: Path | None = None,
) -> AssemblyClearanceReport:
    """Measure box margins and bounded surface gap for source-bound static GLBs."""
    root = root.resolve()
    project_configuration_sources = capture_project_configuration_by_id(root, project_id)
    project_configuration_sources.require_current(root, label="Assembly clearance configuration")
    config = project_configuration_sources.config
    current = hashes(root, config.source_roots)
    project_directory = repo_path(root, project_configuration_sources.entry.source.path).parent
    placement_capture = capture_assembly_contract(root, project_directory, placement_contract)
    clearance_capture = capture_assembly_contract(
        root, project_directory, clearance_contract, label="Clearance"
    )
    clearance = parse_model_text(
        clearance_capture.content.decode("utf-8"), AssemblyClearanceContract
    )
    placement_sha = placement_capture.sha256
    clearance_sha = clearance_capture.sha256
    if clearance.project_id != project_id or clearance.placement_contract_sha256 != placement_sha:
        raise ValueError("Clearance contract does not bind the selected placement contract")

    def verify_inputs() -> None:
        project_configuration_sources.require_current(
            root,
            label="Assembly clearance configuration",
        )
        if hashes(root, config.source_roots) != current:
            raise ValueError("Project source changed during clearance review")
        if (
            digest(placement_capture.path) != placement_sha
            or digest(clearance_capture.path) != clearance_sha
        ):
            raise ValueError("Placement or clearance contract changed during review")

    verify_inputs()
    target = output or Path("build/assembly-clearance") / f"{project_id}-{uuid4().hex[:12]}"
    final_directory = receipt_directory_path(root, target)
    preparation_parent = repo_path(root, "build/assembly-clearance")
    preparation_parent.mkdir(parents=True, exist_ok=True)
    with tempfile.TemporaryDirectory(
        prefix=".assembly-clearance-preparation-",
        dir=preparation_parent,
    ) as preparation_name:
        preparation_directory = Path(preparation_name)
        assembly = build_assembly_review(
            root,
            project_id,
            board_receipt,
            placement_capture.path,
            preparation_directory / "assembly",
            project_configuration_sources=project_configuration_sources,
        )
        if assembly.source_hashes != current:
            raise ValueError("Assembly review uses another project source")
        if (
            assembly.placement_contract != placement_capture.repository_path
            or assembly.placement_contract_sha256 != placement_capture.sha256
        ):
            raise ValueError("Nested assembly review uses another placement contract capture")
        assembly_directory = Path(assembly.output_directory)
        board_copy = assembly_directory / "board.glb"
        if digest(board_copy) != assembly.board_glb_sha256:
            raise ValueError("Retained board model changed during assembly review")
        enclosure_copy = assembly_directory / "enclosure.glb"

        def verify_retained_enclosure() -> None:
            if assembly.status == "READY" and not enclosure_copy.is_file():
                raise ValueError("Retained enclosure model is missing")
            if enclosure_copy.is_file() and digest(enclosure_copy) != assembly.enclosure_sha256:
                raise ValueError("Retained enclosure model changed during clearance review")

        verify_retained_enclosure()
        issues = list(assembly.issues)
        issues.append(
            "Mesh measurements do not establish cavity clearance, fastener or mating-feature fit, "
            "flexible-part clearance, physical tolerance, or fit certification."
        )
        measurement = None
        surface = None
        solid = None
        enclosure_triangles = None
        board_triangles = ()
        if assembly.status == "READY" and assembly.placement is not None:
            try:
                vertices, board_triangles = mesh_geometry(board_copy)
                measurement = measure_free_space_box(
                    vertices,
                    board_unit=assembly.board_unit,
                    enclosure_unit=assembly.enclosure_unit,
                    placement=assembly.placement,
                    free_space=clearance.free_space,
                    required_margin_mm=clearance.required_margin_mm,
                )
            except (OSError, ValueError, TypeError, OverflowError) as exc:
                issues.append(f"Board mesh geometry is unassessed: {exc}")
            if measurement is not None:
                try:
                    enclosure_triangles = mesh_triangles(enclosure_copy)
                    surface = compare_mesh_surfaces(
                        board_triangles,
                        enclosure_triangles,
                        board_unit=assembly.board_unit,
                        enclosure_unit=assembly.enclosure_unit,
                        placement=assembly.placement,
                    )
                except (OSError, ValueError, TypeError, OverflowError) as exc:
                    issues.append(f"Enclosure mesh surface comparison is unassessed: {exc}")
                if (
                    surface is not None
                    and surface.status == "SEPARATED"
                    and enclosure_triangles is not None
                ):
                    try:
                        solid = assess_solid_containment(
                            board_triangles,
                            enclosure_triangles,
                            board_unit=assembly.board_unit,
                            enclosure_unit=assembly.enclosure_unit,
                            placement=assembly.placement,
                        )
                    except (OSError, ValueError, TypeError, OverflowError) as exc:
                        issues.append(f"Enclosure solid containment is unassessed: {exc}")
        else:
            issues.append("A complete placed assembly and board model coverage are required.")
        verify_inputs()

        assembly = assembly.model_copy(
            update={"output_directory": str(final_directory / "assembly")}
        )
        assembly_bytes = model_json_bytes(assembly)
        assembly_sha = hashlib.sha256(assembly_bytes).hexdigest()
        assembly_report_path = (final_directory / "assembly/assembly-review.json").relative_to(root)
        report = AssemblyClearanceReport(
            project_id=project_id,
            status=(
                "MESH_SURFACE_INTERSECTION"
                if surface is not None and surface.status == "INTERSECTING"
                else "ENCLOSURE_SOLID_INTERFERENCE"
                if solid is not None and solid.status == "BOARD_INSIDE_SOLID"
                else "BOX_INTERFERENCE"
                if measurement is not None and measurement.status == "BOX_INTERFERENCE"
                else "LOW_SURFACE_GAP"
                if surface is not None and surface.minimum_gap_mm < clearance.required_margin_mm
                else measurement.status
                if measurement is not None
                else "UNASSESSED"
            ),
            assembly_review=assembly_report_path.as_posix(),
            assembly_review_sha256=assembly_sha,
            clearance_contract=clearance_capture.repository_path,
            clearance_contract_sha256=clearance_sha,
            placement_contract=placement_capture.repository_path,
            placement_contract_sha256=placement_sha,
            board_glb_sha256=assembly.board_glb_sha256,
            enclosure_glb_sha256=assembly.enclosure_sha256,
            source_hashes=current,
            free_space=clearance.free_space,
            required_margin_mm=clearance.required_margin_mm,
            face_margins_mm=measurement.face_margins_mm if measurement is not None else {},
            minimum_margin_mm=measurement.minimum_margin_mm if measurement is not None else None,
            referenced_vertices=measurement.referenced_vertices if measurement is not None else 0,
            surface_status=surface.status if surface is not None else "UNASSESSED",
            surface_gap_mm=surface.minimum_gap_mm if surface is not None else None,
            solid_containment_status=solid.status if solid is not None else "UNASSESSED",
            solid_enclosure_components=solid.enclosure_components if solid is not None else 0,
            solid_board_components=solid.board_components if solid is not None else 0,
            board_triangles=surface.board_triangles if surface is not None else 0,
            enclosure_triangles=surface.enclosure_triangles if surface is not None else 0,
            surface_pairs_tested=surface.tested_pairs if surface is not None else 0,
            first_surface_intersection=surface.first_intersection if surface is not None else None,
            issues=tuple(issues),
            output_directory=str(final_directory),
        )
        index_bytes = render_assembly_clearance(report).encode("utf-8")
        report = report.model_copy(
            update={
                "artifacts_sha256": freeze_path_digest_inventory(
                    {"index.html": hashlib.sha256(index_bytes).hexdigest()}
                )
            }
        )
        report_bytes = model_json_bytes(report)
        board_receipt_path = repo_path(root, assembly.board_receipt)
        enclosure_path = repo_path(root, assembly.enclosure_model)

        def evidence_factory(
            publication: StagedReceiptDirectory,
        ) -> AssemblyClearanceFreshnessEvidence:
            return AssemblyClearanceFreshnessEvidence(
                root=root,
                project_id=project_id,
                configuration=project_configuration_sources,
                source_hashes=current,
                board_receipt_path=board_receipt_path,
                board_receipt_sha256=assembly.board_receipt_sha256,
                placement_contract=placement_capture,
                clearance_contract=clearance_capture,
                enclosure_path=enclosure_path,
                assembly_review=assembly,
                report=report,
                publication=publication,
            )

        with staged_source_bound_receipt_from_factory(
            root, project_id, target, evidence_factory
        ) as (publication, _evidence):
            staged_assembly = publication.staging_directory / "assembly"
            staged_assembly.mkdir()
            for name, expected_sha256 in assembly.artifacts_sha256.items():
                shutil.copy2(assembly_directory / name, staged_assembly / name)
                if digest(staged_assembly / name) != expected_sha256:
                    raise ValueError(
                        f"Retained assembly artifact changed during clearance export: {name}"
                    )
            (staged_assembly / "assembly-review.json").write_bytes(assembly_bytes)
            (publication.staging_directory / "index.html").write_bytes(index_bytes)
            (publication.staging_directory / "assembly-clearance.json").write_bytes(report_bytes)
    return report
