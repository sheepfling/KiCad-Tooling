"""Shared source-validation lifecycle for connector-peer review candidates."""

from __future__ import annotations

from collections.abc import Callable
from dataclasses import dataclass
from typing import ClassVar, Protocol, Self

from .design_lint_rule_types import DesignLintRuleId
from .design_lint_types import Candidate

ConnectorPeerCandidateFields = tuple[str, str, dict[str, tuple[str, ...]]]


class ConnectorPeerSourceEvidence(Protocol):
    """Source snapshot that can prove it is still current before reporting."""

    def validate_current_source(self) -> None: ...


@dataclass(frozen=True, slots=True)
class ConnectorPeerSourceCandidate(Candidate):
    """Project one typed peer snapshot into immutable report fields."""

    source_evidence: ConnectorPeerSourceEvidence
    _candidate_rule_id: ClassVar[DesignLintRuleId]
    _candidate_projection: ClassVar[Callable[..., ConnectorPeerCandidateFields]]
    _projection_mismatch_error: ClassVar[str]

    @classmethod
    def from_source_evidence(
        cls,
        source_evidence: ConnectorPeerSourceEvidence,
    ) -> Self:
        """Construct a candidate only after revalidating its source snapshot."""
        source_evidence.validate_current_source()
        subject, message, evidence = cls._candidate_projection(source_evidence)
        return cls(
            rule_id=cls._candidate_rule_id,
            subject=subject,
            message=message,
            evidence=evidence,
            source_evidence=source_evidence,
        )

    def __post_init__(self) -> None:
        Candidate.__post_init__(self)
        self.source_evidence.validate_current_source()
        subject, message, evidence = type(self)._candidate_projection(self.source_evidence)
        if (
            self.rule_id != self._candidate_rule_id
            or self.subject != subject
            or self.message != message
            or self.evidence != evidence
        ):
            raise ValueError(self._projection_mismatch_error)
