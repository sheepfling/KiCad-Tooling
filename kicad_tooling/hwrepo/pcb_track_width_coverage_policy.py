"""Bind track-width coverage to the current project requirements and board."""

from .design_lint_pcb_coverage_common import map_sha256
from .design_lint_policy_models import DesignLintPolicy
from .pcb_board_source_binding import pcb_board_source_matches
from .pcb_track_width_models import PcbTrackWidthCoverageReport, PcbTrackWidthMap
from .source_state_models import SourceHashInventory


def normalize_track_width_coverage(
    policy: DesignLintPolicy,
    report: PcbTrackWidthCoverageReport | None,
    source_hashes: SourceHashInventory,
    netlist_sha256: str | None = None,
) -> PcbTrackWidthCoverageReport:
    """Reject stale map or board evidence before evaluating width findings."""
    specification = policy.pcb_track_width_map
    override = next(
        (item for item in policy.effective_rules if item.rule_id == "pcb.minimum_track_width"), None
    )
    mode = "review" if override is None else override.mode
    fingerprint = None if specification is None else map_sha256(specification)
    if mode == "off":
        return PcbTrackWidthCoverageReport(status="DISABLED", mode="off", map_sha256=fingerprint)
    if specification is None:
        if report is not None and report.status in {"COMPLETE", "INCOMPLETE"}:
            return PcbTrackWidthCoverageReport(
                status="BLOCKED", issue="Track-width coverage has no current project-authored map"
            )
        return report or PcbTrackWidthCoverageReport()
    if report is None or report.status in {"NOT_REQUESTED", "DISABLED"}:
        issue = "Native PCB geometry evidence was not supplied for the configured track-width map"
    elif report.status in {"COMPLETE", "INCOMPLETE"} and report.map_sha256 != fingerprint:
        issue = "Track-width coverage does not bind the current project-authored map"
    elif report.status in {"COMPLETE", "INCOMPLETE"} and not track_width_entries_match(
        specification, report
    ):
        issue = "Track-width coverage entries differ from the current project-authored map"
    elif (
        report.status in {"COMPLETE", "INCOMPLETE"}
        and source_hashes
        and not pcb_board_source_matches(report.board_path, report.board_sha256, source_hashes)
    ):
        issue = "Track-width coverage differs from the current PCB source"
    elif (
        report.status in {"COMPLETE", "INCOMPLETE"}
        and netlist_sha256 is not None
        and report.netlist_sha256 != netlist_sha256
    ):
        issue = "Track-width coverage differs from the current native netlist"
    else:
        return report.model_copy(update={"mode": mode})
    return PcbTrackWidthCoverageReport(
        status="BLOCKED", mode=mode, map_sha256=fingerprint, issue=issue
    )


def track_width_entries_match(
    specification: PcbTrackWidthMap, report: PcbTrackWidthCoverageReport
) -> bool:
    """Check retained entry identities and thresholds independently of the map digest."""
    if len(specification.requirements) != len(report.entries):
        return False
    return all(
        (
            entry.id,
            entry.net,
            entry.basis,
            entry.minimum_width_um,
            entry.current_screen,
            entry.cross_section_screen,
            entry.authored_minimum_width_um,
            entry.maximum_width_loss_nm,
            entry.width_loss_basis,
            entry.copper_layers,
            entry.maximum_width_um,
            entry.maximum_width_gain_nm,
            entry.width_gain_basis,
            entry.geometry_kind,
        )
        == (
            requirement.id,
            requirement.net,
            requirement.basis,
            requirement.effective_minimum_width_um,
            requirement.current_screen,
            requirement.cross_section_screen,
            requirement.minimum_width_um
            if requirement.current_screen or requirement.cross_section_screen
            else None,
            requirement.maximum_width_loss_nm,
            requirement.width_loss_basis,
            requirement.copper_layers,
            requirement.maximum_width_um,
            requirement.maximum_width_gain_nm,
            requirement.width_gain_basis,
            requirement.geometry_kind,
        )
        for requirement, entry in zip(specification.requirements, report.entries, strict=True)
    )
