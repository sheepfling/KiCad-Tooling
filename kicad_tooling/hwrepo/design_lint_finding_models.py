"""Project decisions and findings owned by deterministic design lint."""

from __future__ import annotations

from collections.abc import Mapping
from typing import Literal, Self, TypeAlias

from pydantic import model_validator

from .design_lint_rule_types import DesignLintRuleId, DesignLintRuleMode
from .finding_evidence import FindingEvidence, freeze_finding_evidence
from .model_primitives import Digest, NonEmptyText, StrictModel


class DesignLintRuleOverride(StrictModel):
    """One project-owned mode decision for a catalogued lint rule."""

    rule_id: DesignLintRuleId
    mode: DesignLintRuleMode
    reason: NonEmptyText


class DesignLintIgnore(StrictModel):
    """One reasoned decision for an exact observed finding fingerprint."""

    rule_id: DesignLintRuleId
    fingerprint: Digest
    reason: NonEmptyText


DesignLintRuleOverrides: TypeAlias = Mapping[DesignLintRuleId, DesignLintRuleOverride]
DesignLintIgnoreIndex: TypeAlias = Mapping[Digest, DesignLintIgnore]


class DesignLintFinding(StrictModel):
    """A deterministic source-bound candidate and its visible policy disposition."""

    rule_id: DesignLintRuleId
    fingerprint: Digest
    subject: NonEmptyText
    message: NonEmptyText
    evidence: FindingEvidence
    mode: DesignLintRuleMode
    disposition: Literal["OPEN", "IGNORED", "RULE_OFF"]
    reason: NonEmptyText | None = None

    @model_validator(mode="after")
    def freeze_evidence(self) -> Self:
        object.__setattr__(self, "evidence", freeze_finding_evidence(self.evidence))
        return self
