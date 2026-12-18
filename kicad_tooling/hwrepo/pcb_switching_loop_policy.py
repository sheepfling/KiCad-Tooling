"""Bind switching-loop report limits to the current authored map."""

from .pcb_switching_loop_models import PcbSwitchingLoopCoverageReport, PcbSwitchingLoopMap


def switching_loop_limits_match(
    specification: PcbSwitchingLoopMap, report: PcbSwitchingLoopCoverageReport
) -> bool:
    """Require every reported limit and ordered edge to match its requirement."""
    if len(specification.requirements) != len(report.entries):
        return False
    for requirement, entry in zip(specification.requirements, report.entries, strict=True):
        if (
            entry.id != requirement.id
            or entry.maximum_area_um2 != requirement.maximum_area_um2
            or len(entry.route_edges) != len(requirement.route_edges)
        ):
            return False
        for edge, observed in zip(requirement.route_edges, entry.route_edges, strict=True):
            if (
                edge.from_pad != observed.from_pad
                or edge.to_pad != observed.to_pad
                or edge.kind != observed.kind
                or edge.maximum_trace_length_nm != observed.maximum_trace_length_nm
                or edge.trace_loss_scope != observed.trace_loss_scope
            ):
                return False
    return True
