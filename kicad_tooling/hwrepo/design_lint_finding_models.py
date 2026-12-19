"""Project decisions and findings owned by deterministic design lint."""

from __future__ import annotations

from collections.abc import Mapping
from typing import Literal

from pydantic import field_validator, model_validator

from .design_lint_ignore_expiry import validate_review_day
from .design_lint_rule_types import DesignLintRuleId
from .model_primitives import Digest, NonEmptyText, StrictModel


class DesignLintRuleOverride(StrictModel):
    """One project-owned mode decision for a catalogued lint rule."""

    rule_id: DesignLintRuleId
    mode: Literal["review", "block", "off"]
    reason: NonEmptyText
    valid_through: str | None = None

    @field_validator("valid_through")
    @classmethod
    def validate_date(cls, value: str | None) -> str | None:
        return validate_review_day(value)


class DesignLintIgnore(StrictModel):
    """One reasoned decision for an exact observed finding fingerprint."""

    rule_id: DesignLintRuleId
    fingerprint: Digest
    reason: NonEmptyText
    valid_through: str | None = None

    @field_validator("valid_through")
    @classmethod
    def validate_date(cls, value: str | None) -> str | None:
        return validate_review_day(value)


class DesignLintFinding(StrictModel):
    """A deterministic source-bound candidate and its visible policy disposition."""

    rule_id: DesignLintRuleId
    fingerprint: Digest
    subject: NonEmptyText
    message: NonEmptyText
    evidence: Mapping[str, tuple[str, ...]]
    mode: Literal["review", "block", "off"]
    disposition: Literal["OPEN", "IGNORED", "RULE_OFF"]
    reason: NonEmptyText | None = None

    @model_validator(mode="after")
    def disposition_matches_mode(self) -> DesignLintFinding:
        """Prevent saved findings from claiming an impossible policy disposition."""
        if (self.mode == "off") != (self.disposition == "RULE_OFF"):
            raise ValueError("RULE_OFF disposition requires and follows off mode")
        if self.disposition == "IGNORED" and self.reason is None:
            raise ValueError("Ignored findings require a recorded reason")
        return self
