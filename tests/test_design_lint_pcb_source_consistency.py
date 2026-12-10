"""Cross-source integrity for PCB evidence grouped in a design-lint report."""

from __future__ import annotations

from typing import Literal, TypeAlias, TypedDict, cast

import pytest

from kicad_tooling.hwrepo.design_lint_report_models import DesignLintReport
from kicad_tooling.hwrepo.model_primitives import Digest, RepositoryPath
from kicad_tooling.hwrepo.pcb_component_inventory_models import PcbComponentInventoryCoverageReport
from kicad_tooling.hwrepo.pcb_decoupling_models import PcbDecouplingCoverageReport
from kicad_tooling.hwrepo.pcb_drc_models import (
    PcbDifferentialPairRuleCoverageEntry,
    PcbDifferentialPairRuleCoverageReport,
    PcbDrcConstraintCoverage,
    PcbSignalPathRuleCoverageEntry,
    PcbSignalPathRuleCoverageReport,
)
from kicad_tooling.hwrepo.pcb_drc_source_evidence import source_inventory_sha256
from kicad_tooling.hwrepo.pcb_keepout_models import PcbKeepoutCoverageReport
from kicad_tooling.hwrepo.pcb_protection_path_models import PcbProtectionPathCoverageReport
from kicad_tooling.hwrepo.pcb_reference_plane_models import PcbReferencePlaneCoverageReport
from kicad_tooling.hwrepo.pcb_rf_antenna_models import PcbRfModuleAntennaCoverageReport
from kicad_tooling.hwrepo.pcb_switching_loop_models import PcbSwitchingLoopCoverageReport
from kicad_tooling.hwrepo.pcb_touch_pad_clearance_models import PcbTouchPadClearanceCoverageReport
from kicad_tooling.hwrepo.pcb_track_width_models import PcbTrackWidthCoverageReport
from kicad_tooling.hwrepo.source_state_models import PathDigestInventory

pytestmark = [pytest.mark.design_lint, pytest.mark.evidence_lint, pytest.mark.pcb_lint]

_BOARD_A = "a" * 64
_BOARD_B = "b" * 64
_BOARD_PATH = "projects/controller/kicad/controller.kicad_pcb"
_PROJECT_PATH = "projects/controller/kicad/controller.kicad_pro"
_RULES_PATH = "projects/controller/kicad/controller.kicad_dru"
_PROJECT_A = "c" * 64
_PROJECT_B = "d" * 64
_RULES_A = "e" * 64
_NATIVE_SUMMARY_PATH = "build/native/drc/summary.json"
_NATIVE_DRC_PATH = "build/native/drc/drc.json"

PcbCoverageReport: TypeAlias = (
    PcbComponentInventoryCoverageReport
    | PcbDecouplingCoverageReport
    | PcbDifferentialPairRuleCoverageReport
    | PcbKeepoutCoverageReport
    | PcbProtectionPathCoverageReport
    | PcbReferencePlaneCoverageReport
    | PcbRfModuleAntennaCoverageReport
    | PcbSignalPathRuleCoverageReport
    | PcbSwitchingLoopCoverageReport
    | PcbTouchPadClearanceCoverageReport
    | PcbTrackWidthCoverageReport
)


class PcbCoverageOverrides(TypedDict, total=False):
    """Known coverage fields accepted by the report-construction fixture."""

    pcb_component_inventory: PcbComponentInventoryCoverageReport
    pcb_decoupling: PcbDecouplingCoverageReport
    pcb_differential_pair_rules: PcbDifferentialPairRuleCoverageReport
    pcb_keepout_coverage: PcbKeepoutCoverageReport
    pcb_protection_path: PcbProtectionPathCoverageReport
    pcb_reference_plane: PcbReferencePlaneCoverageReport
    pcb_rf_module_antenna_coverage: PcbRfModuleAntennaCoverageReport
    pcb_signal_path_rules: PcbSignalPathRuleCoverageReport
    pcb_switching_loop: PcbSwitchingLoopCoverageReport
    pcb_touch_pad_clearance_coverage: PcbTouchPadClearanceCoverageReport
    pcb_track_width: PcbTrackWidthCoverageReport


def _pcb_reports(
    *,
    board_a: str = _BOARD_A,
    board_b: str = _BOARD_A,
    version_a: str = "10.0.5",
    version_b: str = "10.0.5",
    image_a: str = "sha256:image-a",
    image_b: str = "sha256:image-a",
    board_path_a: str = _BOARD_PATH,
    board_path_b: str = _BOARD_PATH,
) -> PcbCoverageOverrides:
    return {
        "pcb_decoupling": PcbDecouplingCoverageReport(
            status="BLOCKED",
            board_path=board_path_a,
            board_sha256=board_a,
            kicad_version=version_a,
            image=image_a,
            issue="Synthetic evidence gap",
        ),
        "pcb_rf_module_antenna_coverage": PcbRfModuleAntennaCoverageReport(
            status="BLOCKED",
            board_path=board_path_b,
            board_sha256=board_b,
            kicad_version=version_b,
            image=image_b,
            issue="Synthetic evidence gap",
        ),
    }


def _report(
    pcb_reports: PcbCoverageOverrides,
    *,
    netlist_sha256: str | None = None,
    source_hashes: PathDigestInventory | None = None,
    status: Literal["PASS", "REVIEW", "FAIL", "BLOCKED"] = "BLOCKED",
) -> DesignLintReport:
    report_source_hashes = source_hashes
    if report_source_hashes is None:
        inferred_hashes: dict[RepositoryPath, Digest] = {}
        for item in cast(tuple[PcbCoverageReport, ...], tuple(pcb_reports.values())):
            if item.board_path is not None and item.board_sha256 is not None:
                inferred_hashes[item.board_path] = item.board_sha256
        report_source_hashes = inferred_hashes
    return DesignLintReport(
        status=status,
        project_id="synthetic-pcb-source-consistency",
        source_hashes=report_source_hashes,
        netlist_sha256=netlist_sha256,
        **pcb_reports,
    )


def _scanned_decoupling(status: Literal["COMPLETE", "INCOMPLETE"]) -> PcbDecouplingCoverageReport:
    return PcbDecouplingCoverageReport(
        status=status,
        mode="review",
        map_sha256=_BOARD_A,
        board_path=_BOARD_PATH,
        board_sha256=_BOARD_A,
        snapshot_path="build/pcb-snapshot.json",
        snapshot_sha256=_BOARD_B,
        probe_sha256="c" * 64,
        kicad_version="10.0.5",
        image="sha256:synthetic",
        netlist_sha256=_BOARD_B,
    )


def _drc_source_hashes(project_sha256: str = _PROJECT_A) -> PathDigestInventory:
    return {
        _PROJECT_PATH: project_sha256,
        _BOARD_PATH: _BOARD_A,
        _RULES_PATH: _RULES_A,
    }


def _scanned_differential_pair_rules(
    source_hashes: PathDigestInventory,
    *,
    native_summary_sha256: str = "f" * 64,
    native_drc_sha256: str = "1" * 64,
) -> PcbDifferentialPairRuleCoverageReport:
    entry = PcbDifferentialPairRuleCoverageEntry(
        id="usb-data",
        basis="Synthetic mapped-pair requirement",
        positive_net="USB_D_P",
        negative_net="USB_D_N",
        pair_selector="USB_D_",
        status="INCOMPLETE",
        constraints=(
            PcbDrcConstraintCoverage(
                constraint="track_width",
                status="MISSING",
                issue="Synthetic missing native rule",
            ),
        ),
    )
    return PcbDifferentialPairRuleCoverageReport(
        status="INCOMPLETE",
        mode="review",
        map_sha256="2" * 64,
        source_inventory_sha256=source_inventory_sha256(source_hashes),
        project_path=_PROJECT_PATH,
        project_sha256=source_hashes[_PROJECT_PATH],
        rules_path=_RULES_PATH,
        rules_sha256=source_hashes[_RULES_PATH],
        board_path=_BOARD_PATH,
        board_sha256=source_hashes[_BOARD_PATH],
        native_summary_path=_NATIVE_SUMMARY_PATH,
        native_summary_sha256=native_summary_sha256,
        native_drc_path=_NATIVE_DRC_PATH,
        native_drc_sha256=native_drc_sha256,
        kicad_version="10.0.5",
        image="sha256:synthetic",
        entries=(entry,),
    )


def _scanned_signal_path_rules(
    source_hashes: PathDigestInventory,
    *,
    native_summary_sha256: str = "f" * 64,
    native_drc_sha256: str = "1" * 64,
) -> PcbSignalPathRuleCoverageReport:
    entry = PcbSignalPathRuleCoverageEntry(
        id="usb-data-path",
        kind="path",
        basis="Synthetic mapped signal-path requirement",
        net="USB_D_P",
        from_pad="J1.1",
        to_pad="U1.1",
        status="INCOMPLETE",
        constraints=(
            PcbDrcConstraintCoverage(
                constraint="length",
                status="MISSING",
                issue="Synthetic missing native rule",
            ),
        ),
    )
    return PcbSignalPathRuleCoverageReport(
        status="INCOMPLETE",
        mode="review",
        map_sha256="3" * 64,
        source_inventory_sha256=source_inventory_sha256(source_hashes),
        project_path=_PROJECT_PATH,
        project_sha256=source_hashes[_PROJECT_PATH],
        rules_path=_RULES_PATH,
        rules_sha256=source_hashes[_RULES_PATH],
        board_path=_BOARD_PATH,
        board_sha256=source_hashes[_BOARD_PATH],
        native_summary_path=_NATIVE_SUMMARY_PATH,
        native_summary_sha256=native_summary_sha256,
        native_drc_path=_NATIVE_DRC_PATH,
        native_drc_sha256=native_drc_sha256,
        pcb_snapshot_path="build/pcb/snapshot.json",
        pcb_snapshot_sha256="4" * 64,
        pcb_command_path="build/pcb/command.json",
        pcb_command_sha256="5" * 64,
        pcb_probe_sha256="6" * 64,
        kicad_version="10.0.5",
        image="sha256:synthetic",
        entries=(entry,),
    )


def test_report_rejects_pcb_coverage_from_different_board_revisions() -> None:
    with pytest.raises(ValueError, match="PCB coverage reports must use one board SHA-256"):
        _report(_pcb_reports(board_b=_BOARD_B))


def test_report_rejects_pcb_coverage_from_different_board_paths() -> None:
    with pytest.raises(ValueError, match="PCB coverage reports must use one board path"):
        _report(_pcb_reports(board_path_b="projects/previous/kicad/controller.kicad_pcb"))


def test_report_rejects_pcb_coverage_from_different_kicad_versions() -> None:
    with pytest.raises(ValueError, match="PCB coverage reports must use one KiCad version"):
        _report(_pcb_reports(version_b="10.0.0"))


def test_report_rejects_pcb_coverage_from_different_native_images() -> None:
    with pytest.raises(ValueError, match="PCB coverage reports must use one native image"):
        _report(_pcb_reports(image_b="sha256:image-b"))


def test_report_accepts_pcb_evidence_from_one_board_and_toolchain() -> None:
    report = _report(_pcb_reports())

    assert report.status == "BLOCKED"
    assert report.pcb_decoupling.board_sha256 == _BOARD_A
    assert report.pcb_rf_module_antenna_coverage.board_sha256 == _BOARD_A


@pytest.mark.parametrize("status", ("COMPLETE", "INCOMPLETE"))
@pytest.mark.parametrize(
    "source_hashes",
    ({}, {"projects/controller/kicad/controller.kicad_pcb": _BOARD_B}),
)
def test_report_rejects_scanned_pcb_coverage_not_matching_report_sources(
    status: Literal["COMPLETE", "INCOMPLETE"],
    source_hashes: PathDigestInventory,
) -> None:
    with pytest.raises(
        ValueError,
        match="Scanned PCB coverage must match this report's board source hash",
    ):
        _report(
            {"pcb_decoupling": _scanned_decoupling(status)},
            netlist_sha256=_BOARD_B,
            source_hashes=source_hashes,
        )


def test_report_accepts_scanned_pcb_coverage_matching_report_sources() -> None:
    report = _report(
        {"pcb_decoupling": _scanned_decoupling("COMPLETE")},
        netlist_sha256=_BOARD_B,
        source_hashes={_BOARD_PATH: _BOARD_A},
        status="PASS",
    )

    assert report.pcb_decoupling.status == "COMPLETE"
    assert report.source_hashes == {_BOARD_PATH: _BOARD_A}


def test_report_rejects_differential_pair_coverage_from_a_stale_source_inventory() -> None:
    current_sources = _drc_source_hashes()
    stale_sources = _drc_source_hashes(project_sha256=_PROJECT_B)

    with pytest.raises(ValueError, match="must match this report's source inventory"):
        _report(
            {"pcb_differential_pair_rules": _scanned_differential_pair_rules(stale_sources)},
            source_hashes=current_sources,
        )


def test_report_rejects_signal_path_coverage_from_a_stale_source_inventory() -> None:
    current_sources = _drc_source_hashes()
    stale_sources = _drc_source_hashes(project_sha256=_PROJECT_B)

    with pytest.raises(ValueError, match="must match this report's source inventory"):
        _report(
            {"pcb_signal_path_rules": _scanned_signal_path_rules(stale_sources)},
            source_hashes=current_sources,
        )


def test_report_rejects_drc_coverage_from_different_native_receipts() -> None:
    source_hashes = _drc_source_hashes()
    pair_rules = _scanned_differential_pair_rules(source_hashes)
    signal_paths = _scanned_signal_path_rules(
        source_hashes,
        native_summary_sha256="7" * 64,
    )

    with pytest.raises(ValueError, match="share one source inventory and receipt"):
        _report(
            {
                "pcb_differential_pair_rules": pair_rules,
                "pcb_signal_path_rules": signal_paths,
            },
            source_hashes=source_hashes,
        )


def test_report_accepts_drc_coverage_from_one_source_inventory_and_receipt() -> None:
    source_hashes = _drc_source_hashes()
    report = _report(
        {
            "pcb_differential_pair_rules": _scanned_differential_pair_rules(source_hashes),
            "pcb_signal_path_rules": _scanned_signal_path_rules(source_hashes),
        },
        source_hashes=source_hashes,
    )

    assert report.pcb_differential_pair_rules.source_inventory_sha256 == source_inventory_sha256(
        source_hashes
    )
    assert report.pcb_signal_path_rules.source_inventory_sha256 == source_inventory_sha256(
        source_hashes
    )


def test_report_preserves_source_identity_blocked_component_inventory() -> None:
    report = _report(
        {
            "pcb_component_inventory": PcbComponentInventoryCoverageReport(
                status="BLOCKED",
                board_path="projects/controller/kicad/controller.kicad_pcb",
                board_sha256=_BOARD_B,
                issue="PCB component inventory board digest differs from the current source",
            )
        },
        source_hashes={
            _BOARD_PATH: _BOARD_A,
        },
    )

    assert report.pcb_component_inventory.status == "BLOCKED"
    assert report.pcb_component_inventory.board_sha256 == _BOARD_B


@pytest.mark.parametrize(
    ("field_name", "coverage"),
    (
        (
            "pcb_component_inventory",
            PcbComponentInventoryCoverageReport(
                status="BLOCKED", netlist_sha256=_BOARD_B, issue="Synthetic evidence gap"
            ),
        ),
        (
            "pcb_decoupling",
            PcbDecouplingCoverageReport(
                status="BLOCKED", netlist_sha256=_BOARD_B, issue="Synthetic evidence gap"
            ),
        ),
        (
            "pcb_keepout_coverage",
            PcbKeepoutCoverageReport(
                status="BLOCKED", netlist_sha256=_BOARD_B, issue="Synthetic evidence gap"
            ),
        ),
        (
            "pcb_protection_path",
            PcbProtectionPathCoverageReport(
                status="BLOCKED", netlist_sha256=_BOARD_B, issue="Synthetic evidence gap"
            ),
        ),
        (
            "pcb_reference_plane",
            PcbReferencePlaneCoverageReport(
                status="BLOCKED", netlist_sha256=_BOARD_B, issue="Synthetic evidence gap"
            ),
        ),
        (
            "pcb_rf_module_antenna_coverage",
            PcbRfModuleAntennaCoverageReport(
                status="BLOCKED", netlist_sha256=_BOARD_B, issue="Synthetic evidence gap"
            ),
        ),
        (
            "pcb_switching_loop",
            PcbSwitchingLoopCoverageReport(
                status="BLOCKED", netlist_sha256=_BOARD_B, issue="Synthetic evidence gap"
            ),
        ),
        (
            "pcb_touch_pad_clearance_coverage",
            PcbTouchPadClearanceCoverageReport(
                status="BLOCKED", netlist_sha256=_BOARD_B, issue="Synthetic evidence gap"
            ),
        ),
        (
            "pcb_track_width",
            PcbTrackWidthCoverageReport(
                status="BLOCKED", netlist_sha256=_BOARD_B, issue="Synthetic evidence gap"
            ),
        ),
    ),
)
def test_report_rejects_pcb_coverage_from_a_different_netlist(
    field_name: str, coverage: PcbCoverageReport
) -> None:
    with pytest.raises(ValueError, match="coverage must use this report's native netlist"):
        _report(
            cast(PcbCoverageOverrides, {field_name: coverage}),
            netlist_sha256=_BOARD_A,
        )


def test_report_accepts_pcb_netlist_coverage_bound_to_its_current_netlist() -> None:
    report = _report(
        {
            "pcb_decoupling": PcbDecouplingCoverageReport(
                status="BLOCKED", netlist_sha256=_BOARD_A, issue="Synthetic evidence gap"
            )
        },
        netlist_sha256=_BOARD_A,
    )

    assert report.netlist_sha256 == _BOARD_A
    assert report.pcb_decoupling.netlist_sha256 == _BOARD_A
