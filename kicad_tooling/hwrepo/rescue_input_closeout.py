"""Freshness closeout for the exact files consumed by local rescue."""

from __future__ import annotations

from typing import Literal

from .catalog_source_documents import require_catalog_document_current
from .discovery import (
    manifest_paths,
    read_project_discovery,
    require_project_config_document_current,
)
from .layout import require_repository_layout_current
from .project_source_hashes import capture_project_source_inventory
from .rescue_input_capture import RescueProjectInputCapture
from .rescue_input_identity import RescueInputCaptureIssue
from .rescue_input_identity_models import RescueInputIdentityManifest


def closeout_rescue_project_inputs(
    capture: RescueProjectInputCapture,
) -> tuple[RescueInputIdentityManifest, tuple[RescueInputCaptureIssue, ...]]:
    """Recheck every policy, source, and exact parser input consumed by rescue."""
    layout_document = capture.layout_document
    discovery_document = capture.discovery_document
    selected_manifest = capture.selected_manifest
    manifest_file = capture.manifest_file
    toolchain_catalog = capture.toolchain_catalog
    config_document = capture.config_document
    source_inventory = capture.source_inventory
    if (
        layout_document is None
        or discovery_document is None
        or selected_manifest is None
        or manifest_file is None
        or toolchain_catalog is None
        or config_document is None
        or source_inventory is None
    ):
        return (
            capture.identity_manifest.model_copy(update={"closeout_state": "INCOMPLETE"}),
            (),
        )

    issues: list[RescueInputCaptureIssue] = []
    selected_manifest_name = selected_manifest.relative_to(capture.root).as_posix()

    def add_issue(location: str, observed: str) -> None:
        issues.append(
            RescueInputCaptureIssue(
                code="SELECTED_SOURCE_CHANGED",
                location=location,
                observed=observed,
            )
        )

    try:
        require_repository_layout_current(capture.root, layout_document)
        current_discovery = read_project_discovery(
            capture.root,
            repository_configuration=layout_document,
        )
        if current_discovery.source != discovery_document.source:
            add_issue(
                discovery_document.source.path,
                "Project discovery policy changed during local rescue.",
            )
    except (OSError, ValueError) as exc:
        add_issue("catalog/projects.json", f"Cannot verify selected-project discovery: {exc}")
        current_discovery = discovery_document

    try:
        current_paths = manifest_paths(
            capture.root,
            capture.project_id,
            discovery_document=current_discovery,
        )
        if current_paths != (selected_manifest,):
            add_issue(
                selected_manifest_name,
                "Selected project discovery became missing, ambiguous, or moved during rescue.",
            )
    except (OSError, ValueError) as exc:
        add_issue("catalog/projects.json", f"Cannot verify selected manifest scope: {exc}")

    for label, check in (
        ("selected manifest", manifest_file.require_current),
        (
            "toolchain catalog",
            lambda: require_catalog_document_current(
                capture.root,
                toolchain_catalog,
                label="Selected toolchain catalog",
            ),
        ),
        (
            "selected project test contract",
            lambda: require_project_config_document_current(
                capture.root,
                config_document,
            ),
        ),
    ):
        try:
            check()
        except (OSError, ValueError) as exc:
            add_issue(selected_manifest_name, f"{label}: {exc}")

    try:
        current_inventory = capture_project_source_inventory(
            capture.root,
            source_inventory.source_roots,
        )
    except (OSError, ValueError) as exc:
        add_issue(
            selected_manifest_name,
            f"Selected source inventory cannot be rechecked: {exc}",
        )
    else:
        inventory_changed = current_inventory.state != source_inventory.state or (
            source_inventory.state == "EVALUATED"
            and current_inventory.inventory != source_inventory.inventory
        )
        if inventory_changed:
            add_issue(
                selected_manifest_name,
                "Selected source membership or bytes changed during local rescue.",
            )

    parser_inputs = list(capture.cad_parser_inputs)
    if capture.design_file is not None:
        parser_inputs.append((config_document.value.project, capture.design_file))
    for label, file_capture in parser_inputs:
        try:
            file_capture.require_current()
        except (OSError, ValueError) as exc:
            add_issue(label, f"Captured parser input changed during local rescue: {exc}")

    existing_issues = capture.identity_manifest.issues
    stale_messages = tuple(issue.observed for issue in issues)
    all_issues = tuple(dict.fromkeys((*existing_issues, *stale_messages)))
    state: Literal["CURRENT", "STALE", "INCOMPLETE"] = (
        "STALE"
        if issues
        else "CURRENT"
        if capture.identity_manifest.capture_state == "COMPLETE"
        else "INCOMPLETE"
    )
    manifest = capture.identity_manifest.model_copy(
        update={"closeout_state": state, "issues": all_issues}
    )
    return manifest, tuple(issues)
