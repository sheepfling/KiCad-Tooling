"""Typed native netlist provenance retained by design-lint reports."""

from __future__ import annotations

from typing import Literal

from .model_primitives import Identifier, NonEmptyText, StrictModel
from .native_netlist_evidence_models import NativeNetlistEvidenceIdentity


class NativeNetlistReportEvidence(StrictModel):
    """Accepted native artifacts bound to one project and summary result."""

    project_id: Identifier
    summary_path: NonEmptyText
    summary_status: Literal["PASS", "FAIL"]
    artifact_identity: NativeNetlistEvidenceIdentity
