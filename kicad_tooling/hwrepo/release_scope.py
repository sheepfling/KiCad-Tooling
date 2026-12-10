"""Source-bound project and variant scope for one release candidate."""

from __future__ import annotations

from dataclasses import dataclass
from pathlib import Path

from .evidence import capture_source_state, require_source_state_capture
from .policy_issue_models import PolicyIssue
from .product_models import (
    ProductRecord,
)
from .product_repository_models import ProductRepository as ProductRepository  # noqa: PLC0414
from .project_configuration_sources import (
    ProjectConfigurationSelection,
)
from .project_models import ProjectRecord
from .release_board_variant_selection import (
    ReleaseBoardVariantSelection,
    require_release_board_variant_sources_current,
    resolve_release_board_variants,
)
from .release_contract_models import (
    ReleaseManifest,
    ReleaseVariant,
)
from .release_model_types import ReleaseClass
from .release_population import (
    verify_board_population as verify_board_population,  # noqa: PLC0414 - compatibility
)
from .release_repository import (
    ReleaseRepositoryCapture,
    configured_toolchains,
    load_release_repository_capture,
    selected_products,
    selected_project_records,
)
from .source_state_models import SourceState


def resolve_variants(root: Path, values: tuple[str, ...]) -> tuple[ReleaseVariant, ...]:
    """Compatibility adapter for source-current release-variant selection."""
    from .release_variants import resolve_variants as select_release_variants

    return select_release_variants(root, values)


@dataclass(frozen=True, slots=True)
class SelectedReleaseScope:
    """Validated release selections sharing one project configuration capture."""

    root: Path
    candidate: ReleaseManifest
    source: SourceState
    capture: ReleaseRepositoryCapture
    project_configuration_selection: ProjectConfigurationSelection
    projects: tuple[ProjectRecord, ...]
    products: tuple[ProductRecord, ...]
    board_variants: ReleaseBoardVariantSelection
    toolchains: frozenset[str]

    def require_request(
        self,
        root: Path,
        candidate: ReleaseManifest,
        source: SourceState,
    ) -> None:
        """Require preparation to use the selection and source captured at preflight."""
        if root.resolve() != self.root:
            raise ValueError("Captured release scope belongs to a different checkout")
        if source != self.source:
            raise ValueError("Source changed after the release scope was captured")
        if candidate != self.candidate:
            raise ValueError("Preparation request differs from its captured release scope")

    def require_current(self, root: Path) -> None:
        """Reject release preparation if captured repository or project sources changed."""
        if root.resolve() != self.root:
            raise ValueError("Captured release scope belongs to a different checkout")
        current_source = require_source_state_capture(
            capture_source_state(root),
            purpose="Release scope source identity could not be reverified",
        )
        if current_source != self.source:
            raise ValueError("Source changed after the release scope was captured")
        self.capture.require_current(root)


def resolve_selected_release_scope(
    root: Path,
    candidate: ReleaseManifest,
    source: SourceState | None = None,
) -> SelectedReleaseScope:
    """Validate release scope and its common toolchain before creating any evidence."""
    root = root.resolve()
    if source is None:
        source = require_source_state_capture(
            capture_source_state(root),
            purpose="Release scope cannot capture repository source identity",
        )
    if source.commit != candidate.source_commit:
        raise ValueError("Release selection commit differs from the captured source")
    capture = load_release_repository_capture(root, candidate)
    repository = capture.repository
    findings: list[PolicyIssue] = list(repository.issues)
    products, selection_issues = selected_products(repository, candidate)
    findings.extend(selection_issues)
    projects = selected_project_records(repository, products, candidate.projects)
    if findings or not projects:
        raise ValueError(f"Invalid release selection: {findings}")
    if candidate.release_class is not ReleaseClass.ENGINEERING_REVIEW and any(
        project.assurance_profile != "production" or project.status != "release_candidate"
        for project in projects
    ):
        raise ValueError(
            "Non-review releases require production-profile release_candidate projects"
        )
    project_configuration_selection = capture.for_projects(
        tuple(project.id for project in projects)
    )
    capture.require_current(root)
    capture.require_catalog_inputs()
    toolchains = configured_toolchains(root, projects, project_configuration_selection)
    if len(toolchains) != 1:
        raise ValueError("Prepare separate release candidates for different toolchains")
    board_variants = resolve_release_board_variants(
        repository,
        candidate.variants,
        (project.id for project in projects),
    )
    require_release_board_variant_sources_current(root, board_variants)
    for project in projects:
        sources = project_configuration_selection.project(project.id)
        if sources is None:
            raise ValueError(f"Release project configuration capture omits {project.id}")
        if (
            board_variants.for_project(project.id).state == "ASSIGNED"
            and sources.entry.manifest.release_exports is None
        ):
            raise ValueError(
                f"{project.id} needs release_exports to apply its product KiCad variant"
            )
    return SelectedReleaseScope(
        root=root,
        candidate=candidate,
        source=source,
        capture=capture,
        project_configuration_selection=project_configuration_selection,
        projects=projects,
        products=products,
        board_variants=board_variants,
        toolchains=toolchains,
    )


def capture_selected_scope(
    root: Path,
    candidate: ReleaseManifest,
    source: SourceState,
) -> SelectedReleaseScope:
    """Capture one source-bound release selection for runner preflight and preparation."""
    scope = resolve_selected_release_scope(root, candidate, source)
    scope.require_current(root)
    return scope


def selected_scope(
    root: Path,
    candidate: ReleaseManifest,
) -> tuple[tuple[ProjectRecord, ...], tuple[ProductRecord, ...]]:
    """Compatibility projection of the selected projects and products."""
    scope = resolve_selected_release_scope(root, candidate)
    return scope.projects, scope.products


def selected_projects(root: Path, candidate: ReleaseManifest) -> tuple[ProjectRecord, ...]:
    """Return projects only after validating the full release and population scope."""
    return selected_scope(root, candidate)[0]
