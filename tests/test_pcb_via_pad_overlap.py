"""Deterministic review of native via drills overlapping fitted SMD pads."""

from __future__ import annotations

from pathlib import Path
from types import SimpleNamespace

import pytest

from kicad_tooling.hwrepo.command_evidence_models import CommandEvidence
from kicad_tooling.hwrepo.contract_coach_models import ContractCoachReport
from kicad_tooling.hwrepo.design_lint_finding_models import DesignLintRuleOverride
from kicad_tooling.hwrepo.design_lint_pcb_coverage_common import PcbGeometrySourceEvidence
from kicad_tooling.hwrepo.design_lint_pcb_geometry_modes import resolve_pcb_geometry_scan_modes
from kicad_tooling.hwrepo.design_lint_policy_models import DesignLintPolicy
from kicad_tooling.hwrepo.electrical import selected_config
from kicad_tooling.hwrepo.pcb_connectivity_observations import (
    PcbFootprintPlacementObservation,
    PcbPadConnectivityObservation,
    PcbViaObservation,
)
from kicad_tooling.hwrepo.pcb_connectivity_snapshot import PcbConnectivitySnapshot
from kicad_tooling.hwrepo.pcb_via_pad import (
    RULE_ID,
    pcb_via_pad_overlap_candidates,
    unavailable_via_pad_overlap_candidates,
)
from kicad_tooling.hwrepo.pcb_via_pad_models import PcbViaPadOverlapObservation
from kicad_tooling.hwrepo.project_models import ProjectKind
from kicad_tooling.hwrepo.project_source_hashes import hash_project_sources
from tests.synthetic_design_lint_project import synthetic_design_lint_project

pytestmark = [
    pytest.mark.design_lint,
    pytest.mark.pcb_lint,
    pytest.mark.design_lint_rule(rule_id=RULE_ID),
]

BOARD_SHA256 = "a" * 64
VIA_ID = "b" * 64
SECOND_VIA_ID = "c" * 64
PROBE_SHA256 = "c" * 64
IMAGE = "registry.example/kicad:10.0.5@sha256:" + "d" * 64


def _snapshot(
    overlaps: tuple[PcbViaPadOverlapObservation, ...] = (),
    *,
    schema_version: str = "24",
    include_overlap_field: bool = True,
    kicad_version: str = "10.0.5",
) -> PcbConnectivitySnapshot:
    pad = PcbPadConnectivityObservation(
        pad="J1.1",
        net="SIGNAL",
        footprint="Synthetic:TestPad",
        dnp=False,
        connected_pads=("J1.1",),
        connected_vias=(),
        connected_zones=(),
        connected_islands=(),
        positions_nm=((10_000_000, 10_000_000),),
        outer_copper_centers=({"x_nm": 10_000_000, "y_nm": 10_000_000, "layer": "F.Cu"},),
    )
    via = PcbViaObservation(
        id=VIA_ID,
        net="SIGNAL",
        x_nm=10_000_000,
        y_nm=10_000_000,
        start_layer="F.Cu",
        end_layer="B.Cu",
        diameter_nm=700_000,
        drill_nm=300_000,
        kind="through",
        multiplicity=1,
    )
    second_via = PcbViaObservation(
        id=SECOND_VIA_ID,
        net="SIGNAL",
        x_nm=12_000_000,
        y_nm=10_000_000,
        start_layer="F.Cu",
        end_layer="B.Cu",
        diameter_nm=700_000,
        drill_nm=300_000,
        kind="through",
        multiplicity=1,
    )
    values = {
        "schema_version": schema_version,
        "board_sha256": BOARD_SHA256,
        "kicad_version": kicad_version,
        "image": IMAGE,
        "probe_sha256": PROBE_SHA256,
        "zones_refilled": True,
        "pads": (pad,),
        "net_ties": (),
        "zones": (),
        "vias": (via, second_via),
        "access_probe_observations": (),
        "access_probe_requests_sha256": None,
        "tracks": (),
        "copper_layers": ("F.Cu", "B.Cu"),
        "rule_areas": (),
        "footprints": (
            PcbFootprintPlacementObservation(
                reference="J1",
                footprint="Synthetic:TestPad",
                dnp=False,
                value="Synthetic",
                position_nm=(10_000_000, 10_000_000),
                orientation_microdegrees=0,
                side="F.Cu",
            ),
        ),
        "edge_cuts": (),
        "drill_holes": (),
        "board_thickness_nm": 1_600_000,
        "touch_pad_clearance_observations": (),
        "touch_pad_clearance_requests_sha256": None,
    }
    if include_overlap_field:
        values["via_pad_overlaps"] = overlaps
    return PcbConnectivitySnapshot(**values)


def _overlap(
    *,
    via_id: str = VIA_ID,
    pad: str = "J1.1",
    layer: str = "F.Cu",
    via_tented: bool = False,
) -> PcbViaPadOverlapObservation:
    return PcbViaPadOverlapObservation(
        via_id=via_id,
        pad=pad,
        layer=layer,  # type: ignore[arg-type]
        via_net="SIGNAL",
        pad_net="SIGNAL",
        via_tented_on_layer=via_tented,
    )


def _evidence(snapshot: PcbConnectivitySnapshot) -> PcbGeometrySourceEvidence:
    return PcbGeometrySourceEvidence(
        board_path="projects/synthetic/kicad/controller.kicad_pcb",
        board_sha256=BOARD_SHA256,
        snapshot_relative_path="build/design-lint/pcb/snapshot.json",
        snapshot_path=Path("build/design-lint/pcb/snapshot.json"),
        snapshot_sha256="e" * 64,
        probe_sha256=PROBE_SHA256,
        snapshot=snapshot,
        command=CommandEvidence(
            argv=("native-pcb-probe",), started_utc="2026-12-01T00:00:00Z", returncode=0
        ),
        command_path=Path("build/design-lint/pcb/native.command.json"),
        command_sha256="f" * 64,
    )


def test_overlap_candidate_carries_source_receipts_and_review_semantics() -> None:
    evidence = _evidence(_snapshot((_overlap(via_tented=True),)))

    (candidate,) = pcb_via_pad_overlap_candidates(evidence, "1" * 64)

    assert candidate.rule_id == RULE_ID
    assert candidate.subject == f"J1.1 via {VIA_ID[:12]} on F.Cu"
    assert "does not establish a fabrication defect" in candidate.message
    assert candidate.evidence["board_sha256"] == (BOARD_SHA256,)
    assert candidate.evidence["snapshot_sha256"] == ("e" * 64,)
    assert candidate.evidence["probe_sha256"] == (PROBE_SHA256,)
    assert candidate.evidence["via_tented_on_layer"] == ("true",)


def test_no_overlap_is_quiet_and_observation_order_does_not_change_candidates() -> None:
    overlaps = (
        _overlap(via_id=SECOND_VIA_ID),
        _overlap(via_id=VIA_ID),
    )
    evidence = _evidence(_snapshot(overlaps))
    reordered = _evidence(_snapshot(tuple(reversed(overlaps))))

    assert pcb_via_pad_overlap_candidates(_evidence(_snapshot()), "1" * 64) == ()
    assert pcb_via_pad_overlap_candidates(evidence, "1" * 64) == pcb_via_pad_overlap_candidates(
        reordered, "1" * 64
    )


def test_schema_24_requires_overlap_inventory_and_schema_23_remains_readable() -> None:
    older = _snapshot(schema_version="23", include_overlap_field=False)
    assert older.schema_version == "23"
    assert _snapshot(schema_version="23").schema_version == "23"

    with pytest.raises(ValueError, match=r"schema v24\+ requires explicit via-pad overlap"):
        _snapshot(schema_version="24", include_overlap_field=False)

    with pytest.raises(ValueError, match=r"requires PCB schema v24\+"):
        _snapshot((_overlap(),), schema_version="23")


def test_via_pad_review_is_opt_in_and_can_be_configured_per_project() -> None:
    config = SimpleNamespace(kind=ProjectKind.PCB)
    default_modes = resolve_pcb_geometry_scan_modes(config, DesignLintPolicy())
    review_modes = resolve_pcb_geometry_scan_modes(
        config,
        DesignLintPolicy(
            rules=(
                DesignLintRuleOverride(
                    rule_id=RULE_ID, mode="review", reason="Synthetic focused regression"
                ),
            )
        ),
    )

    assert default_modes.rules[RULE_ID] == "off"
    assert default_modes.disabled["via_pad_overlap"]
    assert review_modes.rules[RULE_ID] == "review"
    assert not review_modes.disabled["via_pad_overlap"]


def test_unsupported_native_version_and_missing_capture_are_incomplete() -> None:
    unsupported = _evidence(_snapshot((_overlap(),), kicad_version="10.0.6"))
    (candidate,) = pcb_via_pad_overlap_candidates(unsupported, "1" * 64)
    assert candidate.evidence["coverage_status"] == ("INCOMPLETE",)
    assert "observed 10.0.6" in candidate.evidence["issue"][0]

    config = SimpleNamespace(
        project="projects/synthetic/kicad/controller.kicad_pro",
        kicad_version="10.0.5",
        image=IMAGE,
    )
    (unavailable,) = unavailable_via_pad_overlap_candidates(
        config, {"projects/synthetic/kicad/controller.kicad_pcb": BOARD_SHA256}, "probe failed"
    )
    assert unavailable.evidence["coverage_status"] == ("INCOMPLETE",)
    assert unavailable.evidence["board_sha256"] == (BOARD_SHA256,)


def test_enabled_scan_reports_capture_failure_and_default_off_skips_capture(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    from kicad_tooling.hwrepo import design_lint_pcb_geometry_scan as scan_module

    def capture_failed(*_args, **_kwargs):
        raise ValueError("synthetic capture unavailable")

    policy = DesignLintPolicy(
        rules=(
            DesignLintRuleOverride(
                rule_id=RULE_ID, mode="review", reason="Synthetic focused regression"
            ),
        )
    )
    root, _summary = synthetic_design_lint_project(tmp_path, policy)
    config = selected_config(root, "controller")
    source_hashes = hash_project_sources(root, config.source_roots)
    coach = ContractCoachReport(
        status="READY_FOR_REVIEW",
        project_id=config.project_id,
        project_kind=config.kind,
        source_hashes=source_hashes,
        netlist_sha256="1" * 64,
    )
    monkeypatch.setattr(scan_module, "capture_pcb_geometry_source", capture_failed)

    result = scan_module.scan_pcb_geometry(
        root, config, coach, policy, root / "build/native/controller/summary.json"
    )

    (candidate,) = tuple(item for item in result[-1] if item.rule_id == RULE_ID)
    assert candidate.evidence["coverage_status"] == ("INCOMPLETE",)
    assert candidate.evidence["board_sha256"] == (
        source_hashes["projects/controller/kicad/controller.kicad_pcb"],
    )

    default_root, _ = synthetic_design_lint_project(tmp_path / "default-off", DesignLintPolicy())
    default_config = selected_config(default_root, "controller")
    default_hashes = hash_project_sources(default_root, default_config.source_roots)
    default_coach = coach.model_copy(
        update={
            "project_id": default_config.project_id,
            "project_kind": default_config.kind,
            "source_hashes": default_hashes,
        }
    )
    result = scan_module.scan_pcb_geometry(
        default_root,
        default_config,
        default_coach,
        DesignLintPolicy(),
        default_root / "build/native/controller/summary.json",
    )
    assert not any(item.rule_id == RULE_ID for item in result[-1])
