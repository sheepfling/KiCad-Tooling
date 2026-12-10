"""Typed identity rows shared by local-rescue capture and closeout."""

from __future__ import annotations

from dataclasses import dataclass
from pathlib import Path
from typing import Literal

from .diagnostic_input_identity import DiagnosticFileCapture
from .rescue_input_identity_models import (
    RescueInputFileIdentity,
    RescueInputIdentityManifest,
    RescueInputRole,
    RescueSourceFileIdentity,
)

RescueCaptureIssueCode = Literal[
    "RESCUE_SELECTION",
    "SELECTED_MANIFEST",
    "SELECTED_IDENTITY",
    "SELECTED_CONFIG",
    "SELECTED_DESIGN",
    "SELECTED_INVENTORY",
    "SELECTED_SOURCE_CHANGED",
]


@dataclass(frozen=True, slots=True)
class RescueInputCaptureIssue:
    """A typed capture or closeout issue for the rescue facade to render."""

    code: RescueCaptureIssueCode
    location: str
    observed: str


def input_identity(
    role: RescueInputRole,
    path: str,
    sha256: str | None,
    state: Literal["AUTHORED", "DEFAULTED", "CAPTURED"],
) -> RescueInputFileIdentity:
    """Build one validated role-tagged input identity."""
    return RescueInputFileIdentity(role=role, path=path, sha256=sha256, source_state=state)


def identity_for_file(
    root: Path,
    role: Literal["selected_manifest", "selected_design", "cad_parser_input"],
    captured: DiagnosticFileCapture,
) -> RescueInputFileIdentity:
    """Project an absolute stable capture into the portable manifest path space."""
    path = captured.identity.path.relative_to(root).as_posix()
    return input_identity(role, path, captured.identity.sha256, "CAPTURED")


def identity_manifest(
    project_id: str,
    selected_manifest: Path | None,
    *,
    complete: bool,
    source_roots: tuple[str, ...] = (),
    inputs: tuple[RescueInputFileIdentity, ...] = (),
    source_files: tuple[RescueSourceFileIdentity, ...] = (),
    issues: tuple[str, ...] = (),
    closeout: Literal["NOT_CHECKED", "CURRENT", "STALE", "INCOMPLETE"] = "NOT_CHECKED",
) -> RescueInputIdentityManifest:
    """Build one deterministic typed identity record for a rescue run."""
    return RescueInputIdentityManifest(
        project_id=project_id,
        selected_manifest=(None if selected_manifest is None else selected_manifest.as_posix()),
        capture_state="COMPLETE" if complete else "INCOMPLETE",
        closeout_state=closeout,
        source_roots=source_roots,
        inputs=inputs,
        source_files=source_files,
        issues=issues,
    )
