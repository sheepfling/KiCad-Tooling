"""Coverage prompts for project-mapped switching-loop route topology."""

from __future__ import annotations

from dataclasses import dataclass
from hashlib import sha256

from .design_lint_rule_types import DesignLintRuleId
from .design_lint_types import Candidate
from .pcb_switching_loop_models import PcbSwitchingLoopMap, PcbSwitchingLoopRequirement

RULE_ID: DesignLintRuleId = "pcb.switching_loop_route_map_missing"


def _requirement_sha256(requirement: PcbSwitchingLoopRequirement) -> str:
    return sha256(requirement.model_dump_json().encode("utf-8")).hexdigest()


def project_switching_loop_route_map_evidence(
    requirement: PcbSwitchingLoopRequirement,
) -> dict[str, tuple[str, ...]]:
    """Report only the authored coverage gap; do not infer missing edge roles."""
    return {
        "requirement_sha256": (_requirement_sha256(requirement),),
        "switching_loop_id": (requirement.id,),
        "loop_pad_order": tuple(item.pad for item in requirement.loop_pads),
        "return_plane_pads": tuple(item.pad for item in requirement.return_plane_pads),
        "route_edge_count": (str(len(requirement.route_edges)),),
        "route_topology_status": ("NOT_MAPPED",),
    }


@dataclass(frozen=True, slots=True)
class PcbSwitchingLoopRouteMapCandidate(Candidate):
    """A missing edge-role map tied to one exact authored requirement."""

    requirement: PcbSwitchingLoopRequirement

    @classmethod
    def from_requirement(
        cls,
        requirement: PcbSwitchingLoopRequirement,
    ) -> PcbSwitchingLoopRouteMapCandidate:
        if requirement.route_edges:
            raise ValueError("A switching-loop route-map candidate needs missing edge coverage")
        return cls(
            rule_id=RULE_ID,
            subject=f"{requirement.id}: ordered pads {', '.join(item.pad for item in requirement.loop_pads)}",
            message=(
                "No edge-role map is authored for this switching loop. The current review can "
                "measure the pad-center proxy and return plane, but cannot check the declared "
                "trace/component/plane transitions; converter topology is not inferred. Add exact "
                "route edges if routed topology is in scope, or review and disposition this "
                "coverage prompt."
            ),
            evidence=project_switching_loop_route_map_evidence(requirement),
            requirement=requirement,
        )

    def __post_init__(self) -> None:
        Candidate.__post_init__(self)
        if self.rule_id != RULE_ID:
            raise ValueError("Switching-loop route-map candidate must use its catalog rule")
        if self.requirement.route_edges:
            raise ValueError("A mapped route cannot produce a missing-route-map candidate")
        if self.evidence != project_switching_loop_route_map_evidence(self.requirement):
            raise ValueError("Switching-loop route-map evidence must match its authored map")


def switching_loop_route_map_candidates(
    switching_loop_map: PcbSwitchingLoopMap | None,
) -> tuple[Candidate, ...]:
    """Prompt once for each mapped switching loop with no authored edge roles."""
    if switching_loop_map is None:
        return ()
    return tuple(
        PcbSwitchingLoopRouteMapCandidate.from_requirement(requirement)
        for requirement in switching_loop_map.requirements
        if not requirement.route_edges
    )
