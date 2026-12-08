"""Review named return nets omitted from authored PCB width scopes."""

from __future__ import annotations

from collections import Counter

from .design_lint_pcb_coverage_common import map_sha256
from .design_lint_rule_types import DesignLintRuleId
from .design_lint_types import Candidate
from .named_rail_roles import named_rail_role_clue
from .netlist_contract_models import NetlistContract
from .pcb_track_width_models import PcbTrackWidthMap
from .project_models import ProjectKind

RULE_ID: DesignLintRuleId = "pcb.named_return_net_track_width_map_coverage"


def named_return_net_track_width_map_candidates(
    observed: NetlistContract,
    project_kind: ProjectKind | None,
    track_width_map: PcbTrackWidthMap | None,
    netlist_sha256: str | None,
) -> tuple[Candidate, ...]:
    """Prompt for width-map review of exact, recognized return-like net labels.

    Label recognition discovers a possible scope omission. It does not infer
    whether returns must be common, the required width, current capacity, or
    physical PCB connectivity.
    """
    if project_kind not in {ProjectKind.PCB, ProjectKind.PCB_ONLY} or netlist_sha256 is None:
        return ()

    mapped_nets: set[str] = (
        {item.net.casefold() for item in track_width_map.requirements}
        if track_width_map is not None
        else set()
    )
    if "*" in mapped_nets:
        return ()

    net_name_counts = Counter(net.casefold() for net in observed.nets)
    map_fingerprint = map_sha256(track_width_map) if track_width_map is not None else "absent"
    candidates: list[Candidate] = []

    for net, pins in sorted(observed.nets.items(), key=lambda item: (item[0].casefold(), item[0])):
        net_key = net.casefold()
        if (
            net_key in mapped_nets
            or net_name_counts[net_key] != 1
            or not pins
            or named_rail_role_clue(net.rsplit("/", 1)[-1]) != "return-like"
        ):
            continue

        assigned_pins = tuple(sorted(set(pins), key=lambda item: (item.casefold(), item)))
        candidates.append(
            Candidate(
                rule_id=RULE_ID,
                subject=f"{net}: return-like net is absent from track-width review scope",
                message=(
                    f"The source-bound schematic netlist names {net!r} with an exact "
                    "return-like label, but pcb_track_width_map has no entry for it. "
                    "Review whether to author a width requirement. The label does not "
                    "establish shared-ground intent, current, required width, or PCB "
                    "connectivity."
                ),
                evidence={
                    "net": (net,),
                    "assigned_pins": assigned_pins,
                    "netlist_sha256": (netlist_sha256,),
                    "track_width_map_sha256": (map_fingerprint,),
                },
            )
        )
    return tuple(candidates)
