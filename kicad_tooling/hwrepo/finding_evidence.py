"""Named immutable evidence maps shared by lint and review findings."""

from __future__ import annotations

from collections.abc import Mapping
from types import MappingProxyType
from typing import Annotated, TypeAlias

from pydantic import PlainSerializer, Strict, StrictStr, TypeAdapter, ValidationError

_FindingEvidenceMap: TypeAlias = Mapping[str, tuple[str, ...]]
_StrictFindingEvidenceValues: TypeAlias = Annotated[tuple[StrictStr, ...], Strict()]
_RawFindingEvidence: TypeAlias = Mapping[StrictStr, _StrictFindingEvidenceValues]
_FINDING_EVIDENCE_ADAPTER: TypeAdapter[_RawFindingEvidence] = TypeAdapter(_RawFindingEvidence)


def _serialize_finding_evidence(value: _FindingEvidenceMap) -> dict[str, tuple[str, ...]]:
    return dict(value)


FindingEvidence: TypeAlias = Annotated[
    _FindingEvidenceMap,
    PlainSerializer(
        _serialize_finding_evidence,
        return_type=dict[str, tuple[str, ...]],
        when_used="always",
    ),
]


def freeze_finding_evidence(evidence: object) -> _FindingEvidenceMap:
    """Validate the wire shape, detach it, and freeze its string-array values."""
    try:
        validated = _FINDING_EVIDENCE_ADAPTER.validate_python(evidence)
    except ValidationError as error:
        raise TypeError(
            "Finding evidence must be a mapping of string keys to tuples of strings"
        ) from error
    return MappingProxyType(dict(validated))
