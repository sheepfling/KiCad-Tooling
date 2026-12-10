from __future__ import annotations

import subprocess
from collections.abc import Iterable, Mapping
from datetime import UTC, date, datetime
from pathlib import Path
from types import MappingProxyType

from ..git import git_output
from .contracts import read_model, repo_path
from .discovery import load_registry, load_registry_snapshot
from .evidence import capture_source_state
from .evidence import digest as file_digest
from .interface_catalog_models import InterfacesCatalog
from .library_catalog_models import LibrariesCatalog
from .native_evidence import verify_native
from .policy_issue_models import PolicyIssue
from .portable_evidence import verify_release_portable
from .product import load_repository
from .product_models import Assurance, ProductRecord
from .product_repository_models import ProductRepository as ProductRepository  # noqa: PLC0414
from .product_source_inputs import (
    ProductSourceIdentity as ProductSourceIdentity,  # noqa: PLC0414
)
from .project_configuration_sources import (
    ProjectConfigurationSelection,
)
from .project_models import ProjectKind, ProjectRecord
from .release_approval import ReleaseApprovalReview, review_release_approval
from .release_board_variant_selection import (
    project_board_variant_names,
    require_release_board_variant_sources_current,
    resolve_release_board_variants,
)
from .release_catalog_inputs import ReleaseCatalogInputs
from .release_contract_models import (
    DeviationStatus,
    ReleaseArtifactKind,
    ReleaseAssurancePolicy,
    ReleaseManifest,
    ReleaseVariant,
)
from .release_model_types import ReleaseClass
from .release_policy_inputs import capture_release_policy_inputs
from .release_population import (
    capture_release_bom_population,
    verify_board_population_from_source,
)
from .release_population import (
    expected_board_population as expected_board_population,  # noqa: PLC0414
)
from .release_population import (
    verify_board_population as verify_board_population,  # noqa: PLC0414 - compatibility
)
from .release_report_models import ReleaseReadinessReport
from .release_repository import (
    ReleaseRepositoryCapture,
    configured_toolchains,
    issue,
    load_release_repository_capture,
    product_scope,
    selected_products,
    selected_project_records,
)
from .source_state_models import SourceState, SourceStateCaptureResult, SourceStateCaptureStatus

"""Typed, read-only release-readiness validation; it never creates a release."""

MATURITY_ORDER: Mapping[str, int] = MappingProxyType(
    {
        "training": 0,
        "engineering_review": 1,
        "prototype": 2,
        "pilot": 3,
        "production": 4,
    }
)

RELEASE_MATURITY: Mapping[ReleaseClass, str] = MappingProxyType(
    {
        ReleaseClass.ENGINEERING_REVIEW: "engineering_review",
        ReleaseClass.PROTOTYPE: "prototype",
        ReleaseClass.PILOT: "pilot",
        ReleaseClass.PRODUCTION: "production",
    }
)

REQUIRED_ARTIFACT_KINDS: Mapping[ReleaseClass, frozenset[ReleaseArtifactKind]] = MappingProxyType(
    {
        ReleaseClass.ENGINEERING_REVIEW: frozenset({ReleaseArtifactKind.REVIEW_RECORD}),
        ReleaseClass.PROTOTYPE: frozenset(
            {
                ReleaseArtifactKind.BOM,
                ReleaseArtifactKind.SCHEMATIC_EXPORT,
                ReleaseArtifactKind.PCB_EXPORT,
                ReleaseArtifactKind.VALIDATION_REPORT,
            }
        ),
        ReleaseClass.PILOT: frozenset(
            {
                ReleaseArtifactKind.BOM,
                ReleaseArtifactKind.SCHEMATIC_EXPORT,
                ReleaseArtifactKind.PCB_EXPORT,
                ReleaseArtifactKind.VALIDATION_REPORT,
            }
        ),
        ReleaseClass.PRODUCTION: frozenset(
            {
                ReleaseArtifactKind.BOM,
                ReleaseArtifactKind.SCHEMATIC_EXPORT,
                ReleaseArtifactKind.PCB_EXPORT,
                ReleaseArtifactKind.VALIDATION_REPORT,
                ReleaseArtifactKind.FABRICATION_PACKAGE,
                ReleaseArtifactKind.ASSEMBLY_PACKAGE,
            }
        ),
    }
)

ASSURANCE_ORDER: Mapping[Assurance, int] = MappingProxyType(
    {
        Assurance.NOT_APPLICABLE: -1,
        Assurance.UNKNOWN: 0,
        Assurance.ASSUMED: 1,
        Assurance.INFERRED: 2,
        Assurance.OBSERVED: 3,
        Assurance.MANUFACTURER_DOCUMENTED: 4,
        Assurance.VERIFIED: 5,
    }
)


def git(root: Path, *args: str) -> str:
    """Read one Git fact without altering the worktree, index, refs or remotes."""
    return git_output(root, *args)


def selected_board_variants(
    products: Iterable[ProductRecord],
    selections: tuple[ReleaseVariant, ...],
    project_ids: Iterable[str],
) -> dict[str, str]:
    """Compatibility projection for callers of the former mapping return."""
    return project_board_variant_names(products, selections, project_ids)


def _source_capture_issue(
    capture: SourceStateCaptureResult,
    *,
    phase: str,
) -> PolicyIssue:
    status = capture.status
    code = (
        "RELEASE_SOURCE_INVALID"
        if status is SourceStateCaptureStatus.INVALID
        else "RELEASE_SOURCE_UNAVAILABLE"
    )
    detail = capture.failure or status.value
    return issue(code, "repository", f"Repository source capture failed {phase}: {detail}")


def validate_dependencies(
    root: Path,
    projects: Iterable[ProjectRecord],
    manifest: ReleaseManifest,
    *,
    catalog_inputs: ReleaseCatalogInputs | None = None,
) -> tuple[PolicyIssue, ...]:
    """Bind release records to every selected shared-library/interface revision."""
    findings: list[PolicyIssue] = []
    if catalog_inputs is None:
        registry = load_registry(root)
        libraries_catalog = read_model(
            repo_path(root, registry.catalogs.libraries), LibrariesCatalog
        )
        interfaces_catalog = read_model(
            repo_path(root, registry.catalogs.interfaces), InterfacesCatalog
        )
    else:
        libraries_catalog = catalog_inputs.libraries
        interfaces_catalog = catalog_inputs.interfaces
    libraries = {record.id: record for record in libraries_catalog.libraries}
    interfaces = {record.id: record for record in interfaces_catalog.interfaces}
    expected_libraries = {library_id for project in projects for library_id in project.library_ids}
    expected_interfaces = {
        interface_id for project in projects for interface_id in project.interfaces
    }
    release_libraries = {record.id: record for record in manifest.libraries}
    release_interfaces = {record.id: record for record in manifest.interfaces}
    if len(release_libraries) != len(manifest.libraries):
        findings.append(issue("RELEASE_LIBRARY", "libraries", "Duplicate library identity"))
    if len(release_interfaces) != len(manifest.interfaces):
        findings.append(issue("RELEASE_INTERFACE", "interfaces", "Duplicate interface identity"))
    if set(release_libraries) != expected_libraries:
        findings.append(
            issue(
                "RELEASE_LIBRARY", "libraries", "Manifest libraries differ from selected projects"
            )
        )
    if set(release_interfaces) != expected_interfaces:
        findings.append(
            issue(
                "RELEASE_INTERFACE",
                "interfaces",
                "Manifest interfaces differ from selected projects",
            )
        )
    for identifier in sorted(expected_libraries):
        catalog = libraries.get(identifier)
        selected = release_libraries.get(identifier)
        if catalog is None or selected is None:
            continue
        if (
            selected.version != catalog.version
            or selected.provenance_sha256 != catalog.provenance_sha256
            or selected.licensing_sha256 != catalog.licensing_sha256
        ):
            findings.append(
                issue(
                    "RELEASE_LIBRARY", identifier, "Library version or evidence hash does not match"
                )
            )
    for identifier in sorted(expected_interfaces):
        catalog = interfaces.get(identifier)
        selected = release_interfaces.get(identifier)
        if catalog is None or selected is None:
            continue
        if selected.revision != catalog.revision:
            findings.append(
                issue("RELEASE_INTERFACE", identifier, "Interface revision does not match")
            )
    return tuple(findings)


def assurance_policy(root: Path, release_class: ReleaseClass) -> ReleaseAssurancePolicy:
    """Load one explicit assurance floor for the selected release maturity."""
    registry_snapshot = load_registry_snapshot(root)
    return capture_release_policy_inputs(
        root,
        registry_snapshot,
        capture_team_policy=False,
    ).assurance_policy(release_class)


def _release_assurance_policy(
    root: Path,
    release_class: ReleaseClass,
    capture: ReleaseRepositoryCapture | None,
) -> ReleaseAssurancePolicy:
    """Resolve release assurance from the operation capture when available."""
    if capture is None:
        return assurance_policy(root, release_class)
    return capture.policy_inputs.assurance_policy(release_class)


def validate_assurance(
    products: Iterable[ProductRecord],
    policy: ReleaseAssurancePolicy,
) -> tuple[PolicyIssue, ...]:
    """Require every retained semantic claim to meet the maturity-specific floor."""
    findings: list[PolicyIssue] = []
    required = ASSURANCE_ORDER[policy.minimum_assurance]
    for product in products:
        claims = (*product.connections, *product.harnesses, *product.mechanical)
        for claim in claims:
            if ASSURANCE_ORDER[claim.assurance] < required:
                findings.append(
                    issue(
                        "RELEASE_ASSURANCE",
                        claim.id,
                        f"{policy.release_class.value} requires at least "
                        f"{policy.minimum_assurance.value}",
                    )
                )
    return tuple(findings)


def _source_changed_during_release(
    source_at_start: SourceState,
    source_at_end: SourceState,
    manifest: ReleaseManifest,
) -> tuple[PolicyIssue, ...]:
    if (
        source_at_start.commit == manifest.source_commit
        and source_at_start.clean
        and source_at_end != source_at_start
    ):
        return (
            issue(
                "RELEASE_SOURCE_CHANGED",
                "repository",
                "Source changed during release readiness; the final checkout differs from the captured source",
            ),
        )
    return ()


def _capture_release_project_configuration(
    capture: ReleaseRepositoryCapture | None,
    projects: tuple[ProjectRecord, ...],
) -> tuple[ProjectConfigurationSelection | None, tuple[PolicyIssue, ...]]:
    """Narrow the related capture to selected release projects, retaining failures."""
    if capture is None:
        return None, ()
    try:
        return capture.for_projects(tuple(project.id for project in projects)), ()
    except ValueError as exc:
        return None, (issue("RELEASE_DEPENDENCY", "project_configuration", str(exc)),)


def _release_capture_freshness_issues(
    root: Path,
    capture: ReleaseRepositoryCapture | None,
) -> tuple[PolicyIssue, ...]:
    """Report stale project configuration without adding branches to readiness composition."""
    if capture is None:
        return ()
    try:
        capture.require_current(root)
    except (OSError, ValueError) as exc:
        return (issue("RELEASE_SOURCE_CHANGED", "release_sources", str(exc)),)
    return ()


def _release_dependency_issues(
    root: Path,
    projects: tuple[ProjectRecord, ...],
    manifest: ReleaseManifest,
    capture: ReleaseRepositoryCapture | None,
) -> tuple[PolicyIssue, ...]:
    """Validate catalog revisions using the release route's retained source reads."""
    try:
        catalog_inputs = None if capture is None else capture.require_catalog_inputs()
        return validate_dependencies(
            root,
            projects,
            manifest,
            catalog_inputs=catalog_inputs,
        )
    except (OSError, ValueError) as exc:
        return (issue("RELEASE_DEPENDENCY", "catalogs", str(exc)),)


def check(
    root: Path,
    manifest: ReleaseManifest,
    today: date | None = None,
    *,
    capture: ReleaseRepositoryCapture | None = None,
) -> ReleaseReadinessReport:
    """Validate candidate release closure without authorizing build, tag or publication."""
    resolved_root = root.resolve()
    findings: list[PolicyIssue] = []
    source_capture_at_start = capture_source_state(resolved_root)
    source_at_start = source_capture_at_start.source or SourceState()
    if source_capture_at_start.source is None:
        findings.append(_source_capture_issue(source_capture_at_start, phase="before readiness"))
    release_capture = capture
    try:
        if release_capture is None:
            release_capture = load_release_repository_capture(resolved_root, manifest)
        else:
            release_capture.require_current(resolved_root)
        repository = release_capture.repository
    except (OSError, TypeError, ValueError) as exc:
        findings.append(issue("RELEASE_DEPENDENCY", "products", str(exc)))
        release_capture = None
        repository = load_repository(resolved_root, ())
    findings.extend(repository.issues)
    products, selection_issues = selected_products(repository, manifest)
    findings.extend(selection_issues)
    try:
        projects = selected_project_records(repository, products, manifest.projects)
        findings.extend(
            _release_dependency_issues(resolved_root, projects, manifest, release_capture)
        )
    except (OSError, ValueError) as exc:
        findings.append(issue("RELEASE_DEPENDENCY", "projects", str(exc)))
        projects = ()
    project_configuration_selection, configuration_selection_issues = (
        _capture_release_project_configuration(release_capture, projects)
    )
    findings.extend(configuration_selection_issues)
    try:
        head = git(resolved_root, "rev-parse", "HEAD")
        if head != manifest.source_commit:
            findings.append(issue("RELEASE_COMMIT", "source_commit", "Manifest does not name HEAD"))
        if git(resolved_root, "status", "--porcelain=v1", "--untracked-files=all"):
            findings.append(
                issue("RELEASE_DIRTY", "repository", "Release candidate requires a clean worktree")
            )
    except (OSError, subprocess.SubprocessError) as exc:
        findings.append(issue("RELEASE_GIT", "repository", str(exc)))

    required_maturity = RELEASE_MATURITY[manifest.release_class]
    for project in projects:
        if (
            project.kind is ProjectKind.PCB_ONLY
            and manifest.release_class is not ReleaseClass.ENGINEERING_REVIEW
        ):
            findings.append(
                issue(
                    "RELEASE_PROJECT_KIND",
                    project.id,
                    "pcb_only has no authoritative schematic and is limited to engineering review",
                )
            )
        if manifest.release_class is not ReleaseClass.ENGINEERING_REVIEW and (
            project.assurance_profile != "production" or project.status != "release_candidate"
        ):
            findings.append(
                issue(
                    "RELEASE_PROJECT_MATURITY",
                    project.id,
                    "Build releases require production-profile release_candidate projects",
                )
            )
    try:
        findings.extend(
            validate_assurance(
                products,
                _release_assurance_policy(
                    resolved_root,
                    manifest.release_class,
                    release_capture,
                ),
            )
        )
    except (OSError, ValueError) as exc:
        findings.append(issue("RELEASE_ASSURANCE_POLICY", "release_policies", str(exc)))
    for product in products:
        if MATURITY_ORDER[product.maturity] < MATURITY_ORDER[required_maturity]:
            findings.append(
                issue(
                    "RELEASE_MATURITY",
                    product.id,
                    f"{manifest.release_class.value} requires at least {required_maturity}",
                )
            )
        if manifest.release_class is not ReleaseClass.ENGINEERING_REVIEW and (
            product.blocking_issues or any(handoff.open_items for handoff in product.mechanical)
        ):
            findings.append(
                issue("RELEASE_BLOCKER", product.id, "Blocking product or mechanical items remain")
            )

    try:
        used_toolchains = configured_toolchains(
            resolved_root,
            projects,
            project_configuration_selection,
        )
        if manifest.toolchain_id not in used_toolchains or len(used_toolchains) != 1:
            findings.append(
                issue(
                    "RELEASE_TOOLCHAIN",
                    "toolchain_id",
                    "Manifest must match exactly one selected project toolchain",
                )
            )
    except (OSError, ValueError) as exc:
        findings.append(issue("RELEASE_TOOLCHAIN", "toolchain_id", str(exc)))

    try:
        if manifest.evidence is None:
            raise ValueError(
                "Retained portable and native reports are required; PASS labels are insufficient"
            )
        source = source_at_start
        if source.commit != manifest.source_commit or not source.clean:
            raise ValueError("Release evidence requires the clean source commit checked out")
        verify_release_portable(
            resolved_root,
            manifest.evidence.portable,
            source,
            tuple(project.id for project in projects),
            project_configuration_selection=project_configuration_selection,
        )
        if set(manifest.evidence.native) != {project.id for project in projects}:
            raise ValueError("Native evidence must cover exactly the selected projects")
        for project in projects:
            verify_native(
                resolved_root,
                manifest.evidence.native[project.id],
                source,
                project.id,
                project_configuration_sources=(
                    None
                    if project_configuration_selection is None
                    else project_configuration_selection.project(project.id)
                ),
            )
        from .electrical_evidence import required_projects, verify_electrical

        required = required_projects(
            resolved_root,
            projects,
            manifest.release_class,
            project_configuration_selection,
        )
        if set(manifest.evidence.electrical) != set(required):
            raise ValueError(
                "Electrical evidence must cover exactly the selected declared contracts"
            )
        for project_id in required:
            verify_electrical(
                resolved_root,
                manifest.evidence.electrical[project_id],
                source,
                project_id,
                manifest.evidence.native[project_id],
                configuration_sources=(
                    None
                    if project_configuration_selection is None
                    else project_configuration_selection.project(project_id)
                ),
            )
        from .exports import verify_exports

        if not set(manifest.evidence.exports) <= {project.id for project in projects}:
            raise ValueError("Export evidence names an unselected project")
        board_variants = resolve_release_board_variants(
            repository,
            manifest.variants,
            (project.id for project in projects),
        )
        require_release_board_variant_sources_current(resolved_root, board_variants)
        for project in projects:
            board_variant = board_variants.for_project(project.id)
            assembly_variant = (
                board_variant.variant_name if board_variant.state == "ASSIGNED" else None
            )
            exported = manifest.evidence.exports.get(project.id)
            if exported is not None:
                export_report = verify_exports(
                    resolved_root,
                    exported,
                    source,
                    project.id,
                    project.config,
                    assembly_variant,
                    project_configuration_sources=(
                        None
                        if project_configuration_selection is None
                        else project_configuration_selection.project(project.id)
                    ),
                )
                native_bom = capture_release_bom_population(
                    resolved_root,
                    exported,
                    export_report,
                )
                verify_board_population_from_source(
                    products,
                    manifest.variants,
                    project.id,
                    native_bom,
                    product_sources=repository.product_sources,
                )
            elif board_variant.state == "ASSIGNED":
                raise ValueError(
                    f"{project.id} KiCad assembly variant has no native export evidence"
                )
            elif (
                project.kind is ProjectKind.PCB
                and manifest.release_class is ReleaseClass.PRODUCTION
            ):
                raise ValueError(
                    f"Production board {project.id} requires native fabrication and assembly exports"
                )
        require_release_board_variant_sources_current(resolved_root, board_variants)
    except (OSError, ValueError, KeyError, StopIteration) as exc:
        findings.append(issue("RELEASE_EVIDENCE", "evidence", str(exc)))

    artifact_ids: set[str] = set()
    artifact_kinds: set[ReleaseArtifactKind] = set()
    for artifact in manifest.artifacts:
        if artifact.id in artifact_ids:
            findings.append(issue("RELEASE_ARTIFACT", artifact.id, "Duplicate artifact identity"))
        artifact_ids.add(artifact.id)
        artifact_kinds.add(artifact.kind)
        try:
            path = repo_path(resolved_root, artifact.path)
            if not path.is_file():
                raise ValueError("missing artifact")
            actual = file_digest(path)
            if actual != artifact.sha256:
                raise ValueError("SHA-256 does not match")
        except (OSError, ValueError) as exc:
            findings.append(issue("RELEASE_ARTIFACT", artifact.path, str(exc)))
    if not manifest.artifacts:
        findings.append(
            issue("RELEASE_ARTIFACT", "artifacts", "At least one retained artifact is required")
        )
    required_artifact_kinds = set(REQUIRED_ARTIFACT_KINDS[manifest.release_class])
    if not any(project.kind is ProjectKind.PCB for project in projects):
        required_artifact_kinds -= {
            ReleaseArtifactKind.PCB_EXPORT,
            ReleaseArtifactKind.BOM,
            ReleaseArtifactKind.FABRICATION_PACKAGE,
            ReleaseArtifactKind.ASSEMBLY_PACKAGE,
        }
    if manifest.release_class in {ReleaseClass.PILOT, ReleaseClass.PRODUCTION} and any(
        product.harnesses for product in products
    ):
        required_artifact_kinds.add(ReleaseArtifactKind.HARNESS_EXPORT)
    missing_artifact_kinds = sorted(kind.value for kind in required_artifact_kinds - artifact_kinds)
    if missing_artifact_kinds:
        findings.append(
            issue(
                "RELEASE_ARTIFACT_KIND",
                "artifacts",
                f"Required artifact kinds missing: {missing_artifact_kinds}",
            )
        )

    scope = frozenset(
        (
            *[project.id for project in projects],
            *[identifier for product in products for identifier in product_scope(product)],
        )
    )
    evidence = frozenset(
        (*artifact_ids, *(record.id for product in products for record in product.evidence))
    )
    effective_today = today or datetime.now(UTC).date()
    seen_deviations: set[str] = set()
    for deviation in manifest.deviations:
        if deviation.id in seen_deviations:
            findings.append(issue("DEVIATION_ID", deviation.id, "Duplicate deviation identity"))
        seen_deviations.add(deviation.id)
        if not deviation.scope or any(identifier not in scope for identifier in deviation.scope):
            findings.append(
                issue("DEVIATION_SCOPE", deviation.id, "Scope must name selected release IDs")
            )
        if deviation.status is not DeviationStatus.APPROVED:
            findings.append(
                issue("DEVIATION_STATUS", deviation.id, "Release deviation must be approved")
            )
        if deviation.expires < effective_today:
            findings.append(
                issue("DEVIATION_EXPIRY", deviation.id, "Release deviation has expired")
            )
        if not deviation.evidence or any(
            identifier not in evidence for identifier in deviation.evidence
        ):
            findings.append(
                issue("DEVIATION_EVIDENCE", deviation.id, "Deviation needs scoped evidence")
            )

    requires_approval = manifest.release_class is not ReleaseClass.ENGINEERING_REVIEW
    approval_review: ReleaseApprovalReview = review_release_approval(
        resolved_root,
        manifest,
        projects,
        frozenset(artifact_ids),
        effective_today,
        policy_inputs=(None if release_capture is None else release_capture.policy_inputs),
    )
    findings.extend(approval_review.issues)
    if requires_approval and manifest.source_tag is None:
        findings.append(issue("RELEASE_TAG", "source_tag", "Annotated tag is required"))
    if manifest.source_tag is not None:
        try:
            tag_ref = f"refs/tags/{manifest.source_tag}"
            git(resolved_root, "check-ref-format", tag_ref)
            if git(resolved_root, "cat-file", "-t", tag_ref) != "tag":
                findings.append(issue("RELEASE_TAG", "source_tag", "Tag must be annotated"))
            if git(resolved_root, "rev-parse", f"{tag_ref}^{{}}") != manifest.source_commit:
                findings.append(
                    issue("RELEASE_TAG", "source_tag", "Tag does not resolve to source_commit")
                )
        except (OSError, subprocess.SubprocessError) as exc:
            findings.append(issue("RELEASE_TAG", "source_tag", str(exc)))

    source_capture_at_end = capture_source_state(resolved_root)
    if source_capture_at_end.source is None:
        findings.append(_source_capture_issue(source_capture_at_end, phase="after readiness"))
    elif source_capture_at_start.source is not None:
        findings.extend(
            _source_changed_during_release(
                source_capture_at_start.source,
                source_capture_at_end.source,
                manifest,
            )
        )
    findings.extend(_release_capture_freshness_issues(resolved_root, release_capture))
    try:
        approval_review.require_current(resolved_root)
    except (OSError, ValueError) as exc:
        findings.append(issue("RELEASE_SOURCE_CHANGED", "approval_sources", str(exc)))

    return ReleaseReadinessReport(
        release_id=manifest.release_id,
        release_class=manifest.release_class,
        source=source_at_start,
        status="FAIL" if findings else "PASS",
        issues=tuple(findings),
    )
