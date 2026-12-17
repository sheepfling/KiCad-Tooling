"""Review saved ERC exclusions without inferring live violations."""

from __future__ import annotations

import hashlib
import json
from dataclasses import dataclass
from pathlib import Path

from pydantic import BaseModel, ConfigDict, JsonValue

from .contracts import parse_model_text
from .design_lint_types import Candidate
from .project_models import ProjectConfig
from .schematic_erc_settings import source_bound_erc_settings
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
    candidates: list[Candidate] = []
    for exclusion in schematic_erc_exclusions(source.document):
        marker_hash = hashlib.sha256(exclusion.marker.encode("utf-8")).hexdigest()
        candidates.append(
            Candidate(
                rule_id="schematic.erc_exclusion_present",
                subject=f"{source.path}#erc/erc_exclusions/{marker_hash}",
                message="A saved ERC exclusion requires review of the individual exception.",
                evidence={
                    "source_path": (source.path,),
                    "source_sha256": (source.sha256,),
                    "kicad_version": (source.kicad_version,),
                    "exclusion_marker_sha256": (marker_hash,),
                    "serialized_marker": (exclusion.marker,),
                    "exclusion_comment": (exclusion.comment,),
                },
            )
        )
    return tuple(candidates)
