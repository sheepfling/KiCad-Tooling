"""Review saved ERC exclusions without inferring live violations."""

from __future__ import annotations

import hashlib
import json
from dataclasses import dataclass, field
from pathlib import Path

from pydantic import BaseModel, ConfigDict, JsonValue

from .contracts import parse_model_text
from .design_lint_types import Candidate, CandidateEvidenceProjection
from .project_models import ProjectConfig
from .schematic_erc_settings import SourceBoundErcSettings, source_bound_erc_settings
from .source_state_models import SourceHashInventory


class _Settings(BaseModel):
    model_config = ConfigDict(extra="ignore", strict=True)


class _ErcSettings(_Settings):
    erc_exclusions: list[JsonValue] | None = None


class _ProjectSettings(_Settings):
    erc: _ErcSettings | None = None


@dataclass(frozen=True, slots=True)
class ErcExclusion:
    marker: str
    comment: str


@dataclass(frozen=True, slots=True)
class ErcExclusionSnapshot:
    settings: SourceBoundErcSettings
    exclusions: tuple[ErcExclusion, ...] = field(init=False)

    def __post_init__(self) -> None:
        object.__setattr__(self, "exclusions", schematic_erc_exclusions(self.settings.document))


@dataclass(frozen=True, slots=True)
class ErcExclusionFindingEvidence:
    snapshot: ErcExclusionSnapshot
    exclusion: ErcExclusion

    def __post_init__(self) -> None:
        if self.exclusion not in self.snapshot.exclusions:
            raise ValueError("ERC exclusion must belong to the source-bound settings")

    @property
    def settings(self) -> SourceBoundErcSettings:
        return self.snapshot.settings


def _marker_hash(source: ErcExclusionFindingEvidence) -> str:
    return hashlib.sha256(source.exclusion.marker.encode("utf-8")).hexdigest()


def _exclusion_subject(source: ErcExclusionFindingEvidence) -> str:
    return f"{source.settings.path}#erc/erc_exclusions/{_marker_hash(source)}"


def _exclusion_projection(source: ErcExclusionFindingEvidence) -> CandidateEvidenceProjection:
    return CandidateEvidenceProjection(
        rule_id="schematic.erc_exclusion_present",
        evidence={
            "source_path": (source.settings.path,),
            "source_sha256": (source.settings.sha256,),
            "kicad_version": (source.settings.kicad_version,),
            "exclusion_marker_sha256": (_marker_hash(source),),
            "serialized_marker": (source.exclusion.marker,),
            "exclusion_comment": (source.exclusion.comment,),
        },
    )


@dataclass(frozen=True, slots=True)
class ErcExclusionCandidate(Candidate):
    source_evidence: ErcExclusionFindingEvidence

    @classmethod
    def from_source(cls, source: ErcExclusionFindingEvidence) -> ErcExclusionCandidate:
        projection = _exclusion_projection(source)
        return cls(
            rule_id=projection.rule_id,
            subject=_exclusion_subject(source),
            message="A saved ERC exclusion requires review of the individual exception.",
            evidence=projection.evidence,
            source_evidence=source,
        )

    def __post_init__(self) -> None:
        Candidate.__post_init__(self)
        projection = _exclusion_projection(self.source_evidence)
        if (
            self.rule_id != projection.rule_id
            or self.subject != _exclusion_subject(self.source_evidence)
            or self.evidence != projection.evidence
            or self.message != "A saved ERC exclusion requires review of the individual exception."
        ):
            raise ValueError("ERC exclusion candidate must match its source projection")


def schematic_erc_exclusions(document: str) -> tuple[ErcExclusion, ...]:
    """Retain legacy strings, marker/comment pairs, and structured markers."""
    settings = parse_model_text(document, _ProjectSettings)
    records = settings.erc.erc_exclusions if settings.erc else None
    exclusions: dict[str, ErcExclusion] = {}
    for record in records or ():
        marker: JsonValue
        comment: JsonValue = ""
        if isinstance(record, str):
            marker = record
        elif isinstance(record, list) and 1 <= len(record) <= 2:
            marker = record[0]
            if len(record) == 2:
                comment = record[1]
        elif isinstance(record, dict) and "marker" in record:
            if record.keys() - {"marker", "comment"}:
                raise ValueError("Unsupported schematic ERC exclusion fields")
            marker = record["marker"]
            comment = record.get("comment", "")
        else:
            raise ValueError("Unsupported schematic ERC exclusion record")
        if isinstance(marker, dict) and marker:
            marker = json.dumps(marker, sort_keys=True, separators=(",", ":"), ensure_ascii=False)
        if not isinstance(marker, str) or not marker.strip() or not isinstance(comment, str):
            raise ValueError("Invalid schematic ERC exclusion marker or comment")
        if marker in exclusions:
            raise ValueError("Duplicate schematic ERC exclusion marker")
        exclusions[marker] = ErcExclusion(marker, comment)
    return tuple(exclusions[key] for key in sorted(exclusions))


def schematic_erc_exclusion_candidates(
    root: Path, config: ProjectConfig, source_hashes: SourceHashInventory
) -> tuple[Candidate, ...]:
    """Prompt for each saved exclusion in a source-bound schematic project."""
    source = source_bound_erc_settings(root, config, source_hashes)
    if source is None:
        return ()
    snapshot = ErcExclusionSnapshot(source)
    return tuple(
        ErcExclusionCandidate.from_source(ErcExclusionFindingEvidence(snapshot, exclusion))
        for exclusion in snapshot.exclusions
    )
