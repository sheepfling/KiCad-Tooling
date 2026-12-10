from __future__ import annotations

from dataclasses import dataclass
from pathlib import Path

from .contracts import repo_path, write_model
from .evidence import capture_source_state, digest, require_source_state_capture
from .exports import verify_exports
from .generation_outputs import expected_outputs_from_repository
from .markdown import release_review, write_markdown
from .model_primitives import Identifier
from .native_dependencies import prepare_native_dependencies
from .native_dependency_models import NativeDependencyPreparationRequest
from .native_evidence import verify_native
from .portable_evidence import verify_release_portable
from .product_repository_models import ProductRepository as ProductRepository  # noqa: PLC0414
from .project_static_pipeline import run_project_static_pipeline
from .project_static_pipeline_models import ProjectStaticPipelineRequest
from .release_board_variant_selection import (
    require_release_board_variant_sources_current,
)
from .release_contract_models import (
    EvidenceFile,
    ReleaseArtifact,
    ReleaseArtifactKind,
    ReleaseEvidence,
    ReleaseInterface,
    ReleaseLibrary,
    ReleaseManifest,
    ReleaseStatus,
    ReleaseVariant,
)
from .release_model_types import ReleaseClass
from .release_native_runner import run_native
from .release_operation_models import ReleasePreparationRequest
from .release_population import (
    capture_release_bom_population,
    verify_board_population_from_source,
)
from .release_population import (
    verify_board_population as verify_board_population,  # noqa: PLC0414 - compatibility
)
from .release_preparation_failure import (
    write_preparation_failure_receipt as _write_preparation_failure_receipt,
)
from .release_report_models import ScopedReleasePortableReport
from .release_scope import SelectedReleaseScope, resolve_selected_release_scope
from .source_state_models import SourceState


def reference(root: Path, path: Path) -> EvidenceFile:
    return EvidenceFile(path=path.relative_to(root).as_posix(), sha256=digest(path))


@dataclass(slots=True)
class _ReleasePreparationAttempt:
    """Capture the source and output ownership needed for a failure receipt."""

    source: SourceState | None = None
    selected_project_ids: tuple[Identifier, ...] | None = None
    output: Path | None = None


def prepare_request(
    root: Path,
    request: ReleasePreparationRequest,
    *,
    selected_scope: SelectedReleaseScope | None = None,
) -> ReleaseManifest:
    """Prepare one candidate and retain a typed disposition for partial failures."""
    root = root.resolve()
    attempt = _ReleasePreparationAttempt()
    try:
        return _prepare_request(root, request, attempt, selected_scope)
    except Exception as exc:
        if attempt.output is None or attempt.source is None or attempt.selected_project_ids is None:
            raise
        output_name = attempt.output.relative_to(root).as_posix()
        try:
            receipt = _write_preparation_failure_receipt(
                root,
                request,
                attempt.selected_project_ids,
                attempt.source,
                attempt.output,
                exc,
            )
        except Exception as receipt_error:  # noqa: BLE001 - keep the operation error primary
            raise ValueError(
                f"Release preparation failed: {type(exc).__name__}: {exc}; partial outputs "
                f"remain under {output_name}, but the failure receipt could not be written: "
                f"{type(receipt_error).__name__}: {receipt_error}"
            ) from exc
        receipt_name = receipt.relative_to(root).as_posix()
        raise ValueError(
            f"Release preparation failed: {type(exc).__name__}: {exc}; partial outputs "
            f"remain under {output_name}; inspect {receipt_name}"
        ) from exc


def _prepare_request(
    root: Path,
    request: ReleasePreparationRequest,
    attempt: _ReleasePreparationAttempt,
    selected_scope: SelectedReleaseScope | None = None,
) -> ReleaseManifest:
    """Prepare one candidate from a typed project scope and execution request."""
    release_id = request.release_id
    project_ids = request.project_ids
    variants = request.variants
    release_class = request.release_class
    cli = request.cli
    portable = request.portable
    ngspice = request.ngspice
    root = root.resolve()
    source_capture = capture_source_state(root)
    source = require_source_state_capture(
        source_capture,
        purpose="Release preparation cannot verify repository source identity",
    )
    attempt.source = source
    if not source.clean or source.commit is None:
        raise ValueError(
            "Commit the reviewed source first; release preparation requires a clean checkout"
        )
    if (
        request.expected_source_commit is not None
        and source.commit != request.expected_source_commit
    ):
        raise ValueError("Source commit differs from the native-runner preflight capture")
    # Validate caller values before making any output directories.
    candidate = ReleaseManifest(
        release_id=release_id,
        release_class=release_class,
        status=ReleaseStatus.CANDIDATE,
        source_commit=source.commit,
        toolchain_id="pending",
        projects=project_ids,
        variants=variants,
        libraries=(),
        interfaces=(),
        artifacts=(),
    )
    scope = (
        resolve_selected_release_scope(root, candidate, source)
        if selected_scope is None
        else selected_scope
    )
    scope.require_request(root, candidate, source)
    scope.require_current(root)
    repository = scope.capture.repository
    projects = scope.projects
    selected_ids = tuple(project.id for project in projects)
    attempt.selected_project_ids = selected_ids
    products = scope.products
    board_variants = scope.board_variants
    project_configuration_selection = scope.project_configuration_selection
    from .electrical_evidence import required_projects, verify_electrical

    electrical_ids = required_projects(
        root,
        projects,
        release_class,
        project_configuration_selection,
    )
    toolchains = scope.toolchains
    output = repo_path(root, f"build/releases/{release_id}")
    output.mkdir(parents=True, exist_ok=False)
    attempt.output = output
    if portable is None:
        portable = output / "portable.json"
        checks = run_project_static_pipeline(
            root,
            ProjectStaticPipelineRequest(project_ids=selected_ids),
            project_configuration_selection=project_configuration_selection,
        )
        current_source = require_source_state_capture(
            capture_source_state(root),
            purpose="Source identity could not be reverified after portable checks",
        )
        if current_source != source:
            raise ValueError("Source changed while running selected portable checks")
        write_model(
            portable,
            ScopedReleasePortableReport(
                source=source,
                projects=selected_ids,
                checks=checks,
            ),
        )
    else:
        portable = repo_path(root, portable.as_posix())
    portable_reference = reference(root, portable)
    verify_release_portable(
        root,
        portable_reference,
        source,
        selected_ids,
        project_configuration_selection=project_configuration_selection,
    )
    dependencies: Path | None = None
    if cli is None:
        dependencies = Path(f"build/release-deps/{release_id}")
        dependency_project = project_configuration_selection.project(projects[0].id)
        if dependency_project is None:
            raise ValueError(f"Release project configuration capture omits {projects[0].id}")
        prepare_native_dependencies(
            NativeDependencyPreparationRequest(
                root=root,
                image=dependency_project.config.image,
                output=dependencies,
            )
        )
    native: dict[str, EvidenceFile] = {}
    exports: dict[str, EvidenceFile] = {}
    electrical: dict[str, EvidenceFile] = {}
    for project in projects:
        require_release_board_variant_sources_current(root, board_variants)
        project_sources = project_configuration_selection.project(project.id)
        if project_sources is None:
            raise ValueError(f"Release project configuration capture omits {project.id}")
        native_output = output / "native" / project.id
        run_native(
            root,
            project,
            native_output,
            cli,
            dependencies,
            project_configuration_sources=project_sources,
        )
        native_reference = reference(root, native_output / "summary.json")
        verify_native(
            root,
            native_reference,
            source,
            project.id,
            project_configuration_sources=project_sources,
        )
        native[project.id] = native_reference
        if project.id in electrical_ids:
            from .electrical_operation_models import ElectricalAnalysisRequest
            from .electrical_runner import analyze_request

            electrical_output = output / "electrical" / project.id
            analysis = analyze_request(
                root,
                ElectricalAnalysisRequest(
                    project_id=project.id,
                    output=electrical_output,
                    native_summary=native_output / "summary.json",
                    cli=cli or "kicad-cli",
                    ngspice=ngspice,
                    runner_mode="container" if cli is None else "local",
                ),
                project_configuration_sources=project_sources,
            )
            if analysis.status != "PASS":
                raise ValueError(
                    f"Electrical checks failed for {project.id}; see {electrical_output}"
                )
            electrical[project.id] = reference(root, electrical_output / "electrical.json")
            verify_electrical(
                root,
                electrical[project.id],
                source,
                project.id,
                native[project.id],
                configuration_sources=project_sources,
            )
        manifest = project_sources.entry.manifest
        if manifest.release_exports is not None:
            export_output = output / "exports" / project.id
            board_variant = board_variants.for_project(project.id)
            require_release_board_variant_sources_current(root, board_variants)
            assembly_variant = (
                board_variant.variant_name if board_variant.state == "ASSIGNED" else None
            )
            run_native(
                root,
                project,
                export_output,
                cli,
                dependencies,
                export_only=True,
                assembly_variant=assembly_variant,
                project_configuration_sources=project_sources,
                expected_source_commit=source.commit,
            )
            export_reference = reference(root, export_output / "exports.json")
            export_report = verify_exports(
                root,
                export_reference,
                source,
                project.id,
                project.config,
                assembly_variant,
                project_configuration_sources=project_sources,
            )
            native_bom = capture_release_bom_population(root, export_reference, export_report)
            verify_board_population_from_source(
                products,
                variants,
                project.id,
                native_bom,
                product_sources=repository.product_sources,
            )
            exports[project.id] = export_reference
        elif board_variants.for_project(project.id).state == "ASSIGNED":
            raise ValueError(f"{project.id} KiCad assembly variant has no native export evidence")
    # Only retain projections of selected product variants in this candidate.
    projections = expected_outputs_from_repository(repository, selected_ids)
    for selection in variants:
        for name, content in projections.items():
            if f"/{selection.product}/build/{selection.variant}." in name:
                destination = output / "products" / selection.product / Path(name).name
                destination.parent.mkdir(parents=True, exist_ok=True)
                destination.write_bytes(content)
    write_markdown(
        output / "review.md",
        release_review(
            release_id,
            source.commit,
            release_class.value,
            (
                (
                    project.id,
                    "PASS — retained electrical evidence"
                    if project.id in electrical
                    else "NOT_CONFIGURED — electrical analysis not assessed",
                )
                for project in projects
            ),
        ),
    )
    artifacts = tuple(
        ReleaseArtifact(
            id=f"artifact-{index}",
            kind=artifact_kind(path, output),
            path=path.relative_to(root).as_posix(),
            sha256=digest(path),
            intended_use="Release candidate review; see approval and release class.",
        )
        for index, path in enumerate(sorted(output.rglob("*")))
        if path.is_file()
    )
    catalogs = scope.capture.require_catalog_inputs()
    library_ids = {identifier for project in projects for identifier in project.library_ids}
    interface_ids = {identifier for project in projects for identifier in project.interfaces}
    libraries = catalogs.libraries
    interfaces = catalogs.interfaces
    candidate = candidate.model_copy(
        update={
            "toolchain_id": next(iter(toolchains)),
            "libraries": tuple(
                ReleaseLibrary(
                    id=library.id,
                    version=library.version,
                    provenance_sha256=library.provenance_sha256,
                    licensing_sha256=library.licensing_sha256,
                )
                for library in libraries.libraries
                if library.id in library_ids
            ),
            "interfaces": tuple(
                ReleaseInterface(id=interface.id, revision=interface.revision)
                for interface in interfaces.interfaces
                if interface.id in interface_ids
            ),
            "artifacts": artifacts,
            "evidence": ReleaseEvidence(
                portable=portable_reference, native=native, exports=exports, electrical=electrical
            ),
        }
    )
    current_source = require_source_state_capture(
        capture_source_state(root),
        purpose="Source identity could not be reverified after release preparation",
    )
    if current_source != source:
        raise ValueError(
            "Source changed while preparing the release; retained outputs are not a candidate"
        )
    require_release_board_variant_sources_current(root, board_variants)
    scope.require_current(root)
    write_model(output / "manifest.json", candidate)
    return candidate


def prepare(
    root: Path,
    release_id: str,
    project_ids: tuple[str, ...],
    variants: tuple[ReleaseVariant, ...] = (),
    release_class: ReleaseClass = ReleaseClass.ENGINEERING_REVIEW,
    cli: str | None = None,
    portable: Path | None = None,
    ngspice: str = "ngspice",
) -> ReleaseManifest:
    """Compatibility adapter for the established release-preparation arguments."""
    return prepare_request(
        root,
        ReleasePreparationRequest(
            release_id=release_id,
            project_ids=project_ids,
            variants=variants,
            release_class=release_class,
            cli=cli,
            portable=portable,
            ngspice=ngspice,
        ),
    )


def artifact_kind(path: Path, output: Path) -> ReleaseArtifactKind:
    relative = path.relative_to(output)
    if path.name == "review.md":
        return ReleaseArtifactKind.REVIEW_RECORD
    if path.name.endswith("bom.csv"):
        return ReleaseArtifactKind.BOM
    if "review" in relative.parts and path.name == "schematic.pdf":
        return ReleaseArtifactKind.SCHEMATIC_EXPORT
    if "review" in relative.parts and path.name == "pcb.pdf":
        return ReleaseArtifactKind.PCB_EXPORT
    if "fabrication" in relative.parts:
        return ReleaseArtifactKind.FABRICATION_PACKAGE
    if "assembly" in relative.parts:
        return ReleaseArtifactKind.ASSEMBLY_PACKAGE
    if "schematic" in relative.parts and path.suffix == ".svg":
        return ReleaseArtifactKind.SCHEMATIC_EXPORT
    if path.name == "pcb.svg":
        return ReleaseArtifactKind.PCB_EXPORT
    if ".harness-schedule." in path.name:
        return ReleaseArtifactKind.HARNESS_EXPORT
    return ReleaseArtifactKind.VALIDATION_REPORT
