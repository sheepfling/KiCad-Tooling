"""Register release workflow tools over shared path-safe release operations."""

from __future__ import annotations

from collections.abc import Sequence
from pathlib import Path
from threading import Lock

from mcp.server import MCPServer
from mcp.types import ToolAnnotations

from . import mcp_release_workflow as workflow
from .doctor import NativeRunner
from .mcp_server_guardrails import service_operation
from .release_contract_models import ReleaseManifest
from .release_package_models import ReleasePackageReport
from .release_report_models import ReleaseExportReport, ReleaseReadinessReport


def register_project_export_tool(
    server: MCPServer[None],
    root: Path,
    operation: Lock,
    execution: ToolAnnotations,
) -> None:
    """Register native project export under the host's existing check gate."""

    def export_project(
        project_id: str,
        export_id: str,
        runner: NativeRunner = "auto",
        assembly_variant: str | None = None,
    ) -> ReleaseExportReport:
        """Export Gerbers, drills, placements and assembly/purchasing BOMs for review.

        Requires clean committed source, declared export settings and exact KiCad.
        Writes fresh ignored evidence only. Export success is not release approval.
        """
        with service_operation(operation):
            return workflow.export_project(root, project_id, export_id, runner, assembly_variant)

    server.tool(annotations=execution)(export_project)


def register_release_preparation_tools(
    server: MCPServer[None],
    root: Path,
    operation: Lock,
    execution: ToolAnnotations,
) -> None:
    """Register source-checked review preparation under the existing execution gate."""

    def prepare_review(
        project_id: str,
        release_id: str,
        runner: NativeRunner = "auto",
    ) -> ReleaseManifest:
        """Prepare a review candidate with portable/native/export and declared electrical evidence.

        Declared electrical checks require the exact ngspice on the server's startup PATH.
        Requires clean committed source and an exact runner. Never creates production
        approval, a tag, a purchase or a manufacturing authorization.
        """
        with service_operation(operation):
            return workflow.prepare_review(root, project_id, release_id, runner)

    server.tool(annotations=execution)(prepare_review)

    def prepare_review_scope(
        release_id: str,
        project_ids: Sequence[str] | None = None,
        variants: Sequence[str] | None = None,
        portable: str | None = None,
        runner: NativeRunner = "auto",
    ) -> ReleaseManifest:
        """Prepare multiple projects or explicit PRODUCT:VARIANT choices for review.

        Requires clean committed source, one common toolchain and exact native
        checks. Declared electrical checks and their source-bound logs/waveforms are required.
        Optional portable evidence must be a source-bound build artifact.
        The candidate remains engineering_review without approval or manufacture authority.
        """
        with service_operation(operation):
            return workflow.prepare_review_scope(
                root,
                release_id,
                tuple(project_ids or ()),
                tuple(variants or ()),
                portable,
                runner,
            )

    server.tool(annotations=execution)(prepare_review_scope)


def register_release_tools(
    server: MCPServer[None],
    root: Path,
    operation: Lock,
    read_only: ToolAnnotations,
    create_only: ToolAnnotations,
    *,
    allow_exports: bool,
) -> None:
    """Bind read-only release checks and separately gated archive operations."""

    def check_release(manifest: str) -> ReleaseReadinessReport:
        """Verify a retained release manifest and source evidence; creates no approval."""
        with service_operation(operation):
            return workflow.check_release(root, manifest)

    server.tool(annotations=read_only)(check_release)

    def verify_package(archive: str) -> ReleasePackageReport:
        """Verify an ignored ZIP through temporary restore without running project code."""
        with service_operation(operation):
            return workflow.verify_package(root, archive)

    server.tool(annotations=read_only)(verify_package)

    if allow_exports:

        def package_release(manifest: str, package_id: str) -> ReleasePackageReport:
            """Package retained release evidence into a fresh ignored ZIP; no publishing."""
            with service_operation(operation):
                return workflow.package_release(root, manifest, package_id)

        server.tool(annotations=create_only)(package_release)

        def restore_package(archive: str, restore_id: str) -> ReleasePackageReport:
            """Restore an ignored ZIP to a fresh checkout without running its scripts."""
            with service_operation(operation):
                return workflow.restore_package(root, archive, restore_id)

        server.tool(annotations=create_only)(restore_package)
