"""Typed changes between verification-history evidence and source records."""

from __future__ import annotations

from typing import Literal

from .catalog_source_models import CatalogSourceIdentity
from .comparison_change import change_state
from .comparison_change_models import Change
from .model_primitives import Digest, Identifier, RepositoryPath, StrictModel
from .review_overview_models import OverviewKind
from .verification_history_identity_models import HistoryEvidence
from .verification_history_types import CheckState, StageName, StageState


class HistoryEvidenceChange(StrictModel):
    kind: OverviewKind
    change: Change
    before: HistoryEvidence
    after: HistoryEvidence


class HistoryCheckChange(StrictModel):
    name: Identifier
    before: CheckState
    after: CheckState
    detail: str = ""


class HistoryStageChange(StrictModel):
    name: StageName
    change: Change
    before: StageState
    after: StageState


def validate_history_evidence_and_stage_changes(
    evidence_changes: tuple[HistoryEvidenceChange, ...],
    stage_changes: tuple[HistoryStageChange, ...],
) -> None:
    """Check recorded deltas against their retained before/after values."""
    for item in evidence_changes:
        if item.before.kind != item.kind or item.after.kind != item.kind:
            raise ValueError("Evidence change kind must match its retained before/after records")
        if item.change != change_state(item.before, item.after):
            raise ValueError("Evidence change labels must match retained before/after records")
    for item in stage_changes:
        if item.change != change_state(item.before, item.after):
            raise ValueError("Stage change labels must match retained before/after states")


class HistorySourceChange(StrictModel):
    path: RepositoryPath
    change: Change
    before_sha256: Digest | None = None
    after_sha256: Digest | None = None


class HistoryToolchainCatalogChange(StrictModel):
    change: Change = "UNCHANGED"
    before_source: CatalogSourceIdentity | None = None
    after_source: CatalogSourceIdentity | None = None
    before_relation: Literal["CURRENT", "HISTORICAL", "UNKNOWN"] = "UNKNOWN"
    after_relation: Literal["CURRENT", "HISTORICAL", "UNKNOWN"] = "UNKNOWN"


class HistoryFindingChange(StrictModel):
    origin: Literal["ERC", "DRC", "DESIGN_LINT"]
    rule: str
    title: str
    change: Literal["ADDED", "REMOVED", "CHANGED_FINGERPRINT", "CHANGED_DETAIL", "UNCHANGED"]
    before_fingerprint: Digest | None = None
    after_fingerprint: Digest | None = None
    explanation: str = ""
