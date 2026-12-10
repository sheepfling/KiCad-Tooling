"""Shared artifact-hash integrity checks for review overview receipts."""

from __future__ import annotations

from collections.abc import Mapping
from pathlib import Path

from .review_overview_evidence import ReviewContext, artifact_issues


def receipt_artifact_integrity(
    context: ReviewContext, path: Path, recorded: Mapping[str, str]
) -> tuple[tuple[str, ...], tuple[str, ...]]:
    if not recorded:
        return (), ("Receipt has no artifact hash inventory.",)
    if len(recorded) > 2000:
        return (), ("Artifact inventory exceeds the 2000-file review limit.",)
    return artifact_issues(context, path.parent, recorded), ()
