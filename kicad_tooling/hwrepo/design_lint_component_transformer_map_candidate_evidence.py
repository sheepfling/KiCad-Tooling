"""Source-bound findings for mapped transformer winding groups."""

from __future__ import annotations

import hashlib
import json
from dataclasses import dataclass

from .component_transformer_winding_map import (
    TransformerWindingMapIssue,
    TransformerWindingNetOverlap,
    evaluate_transformer_winding_map_entry,
)
from .component_transformer_winding_map_models import TransformerWindingMap
from .design_lint_rule_types import DesignLintRuleId
from .design_lint_types import Candidate, CandidateEvidenceProjection
from .netlist_contract_models import NetlistContract

_MAP_MISMATCH: DesignLintRuleId = "component.transformer_winding_map_mismatch"
_SHARED_NET: DesignLintRuleId = "component.mapped_transformer_winding_groups_share_net"


def _winding_map_digest(winding_map: TransformerWindingMap) -> str:
    payload = winding_map.model_dump(mode="json")
    payload["requirements"] = sorted(
        payload["requirements"], key=lambda item: (item["id"].casefold(), item["id"])
    )
    for requirement in payload["requirements"]:
        requirement["sides"] = sorted(
            requirement["sides"], key=lambda item: (item["id"].casefold(), item["id"])
        )
        for side in requirement["sides"]:
            side["pins"] = sorted(
                side["pins"], key=lambda item: (item["number"].casefold(), item["number"])
            )
    encoded = json.dumps(payload, sort_keys=True, separators=(",", ":")).encode("utf-8")
    return hashlib.sha256(encoded).hexdigest()


@dataclass(frozen=True, slots=True)
class TransformerWindingMapFindingEvidence:
    """One mapped transformer mismatch or cross-side shared-net observation."""

    observed: NetlistContract
    winding_map: TransformerWindingMap
    requirement_id: str
    issue: TransformerWindingMapIssue | None = None
    overlap: TransformerWindingNetOverlap | None = None

    def __post_init__(self) -> None:
        self.validate_current_source()

    def validate_current_source(self) -> None:
        """Require the retained winding result to match the current map and netlist."""
        if (self.issue is None) == (self.overlap is None):
            raise ValueError("Transformer map evidence needs one mismatch or shared-net result")
        requirements = tuple(
            item
            for item in self.winding_map.requirements
            if item.id.casefold() == self.requirement_id.casefold()
        )
        if len(requirements) != 1:
            raise ValueError("Transformer map evidence must retain one exact requirement")
        result = evaluate_transformer_winding_map_entry(requirements[0], self.observed)
        if self.issue is not None and (result.issues != (self.issue,) or result.overlaps):
            raise ValueError("Transformer map mismatch evidence must match its native source")
        if self.overlap is not None and (self.overlap not in result.overlaps or result.issues):
            raise ValueError("Transformer shared-net evidence must match its native source")


def project_transformer_winding_map_evidence(
    source: TransformerWindingMapFindingEvidence,
) -> CandidateEvidenceProjection:
    """Project exact map and native-netlist evidence into named finding fields."""
    source.validate_current_source()
    requirements = tuple(
        item
        for item in source.winding_map.requirements
        if item.id.casefold() == source.requirement_id.casefold()
    )
    if len(requirements) != 1:
        raise ValueError("Transformer map projection requires one exact requirement")
    requirement = requirements[0]
    common = {
        "map_id": (requirement.id,),
        "reference": (requirement.reference,),
        "part_id": (requirement.expected_part_id,),
        "symbol": (requirement.expected_symbol,),
        "footprint": (requirement.expected_footprint,),
        "map_basis": (requirement.basis,),
        "map_sha256": (_winding_map_digest(source.winding_map),),
    }
    if source.issue is not None:
        return CandidateEvidenceProjection(
            rule_id=_MAP_MISMATCH,
            evidence={
                **common,
                "mapping_issues": source.issue.messages,
            },
        )
    if source.overlap is None:
        raise ValueError("Transformer map projection has no supported outcome")
    return CandidateEvidenceProjection(
        rule_id=_SHARED_NET,
        evidence={
            **common,
            "shared_net": (source.overlap.net,),
            "shared_sides": source.overlap.sides,
            "pin_assignments": source.overlap.pin_assignments,
        },
    )


@dataclass(frozen=True, slots=True)
class TransformerWindingMapCandidate(Candidate):
    """Candidate whose projected fields remain bound to its exact map and netlist."""

    source_evidence: TransformerWindingMapFindingEvidence

    @classmethod
    def from_source_evidence(
        cls,
        source_evidence: TransformerWindingMapFindingEvidence,
        *,
        subject: str,
        message: str,
    ) -> TransformerWindingMapCandidate:
        projection = project_transformer_winding_map_evidence(source_evidence)
        return cls(
            rule_id=projection.rule_id,
            subject=subject,
            message=message,
            evidence=projection.evidence,
            source_evidence=source_evidence,
        )

    def __post_init__(self) -> None:
        Candidate.__post_init__(self)
        projection = project_transformer_winding_map_evidence(self.source_evidence)
        if self.rule_id != projection.rule_id or self.evidence != projection.evidence:
            raise ValueError("Transformer winding-map fields must match source evidence")
