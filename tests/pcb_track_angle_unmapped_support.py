"""Shared synthetic geometry for unmapped track-angle rule regressions."""

from __future__ import annotations

from pathlib import Path

from kicad_tooling.hwrepo.command_evidence_models import CommandEvidence
from kicad_tooling.hwrepo.design_lint_finding_models import DesignLintRuleOverride
from kicad_tooling.hwrepo.design_lint_pcb_coverage_common import PcbGeometrySourceEvidence
from kicad_tooling.hwrepo.design_lint_policy_models import DesignLintPolicy
from kicad_tooling.hwrepo.design_lint_rule_types import DesignLintRuleId
from kicad_tooling.hwrepo.pcb_connectivity_observations import PcbTrackObservation
from kicad_tooling.hwrepo.pcb_connectivity_snapshot import PcbConnectivitySnapshot
from kicad_tooling.hwrepo.pcb_track_angle_models import (
    PcbTrackAngleMap,
    PcbTrackAngleRequirement,
)
from kicad_tooling.hwrepo.pcb_track_angle_unmapped_geometry import RULE_ID as ACUTE_RULE_ID

_SHA = "a" * 64
_TRACK_A = "00000000-0000-0000-0000-000000000001"
_TRACK_B = "00000000-0000-0000-0000-000000000002"


def _track(
    uuid: str,
    start: tuple[int, int],
    end: tuple[int, int],
    *,
    net: str = "DATA",
    start_tracks: tuple[str, ...] = (),
    end_tracks: tuple[str, ...] = (),
    kind: str = "segment",
) -> PcbTrackObservation:
    return PcbTrackObservation(
        uuid=uuid,
        net=net,
        layer="F.Cu",
        width_nm=250_000,
        start_nm=start,
        end_nm=end,
        geometry_kind=kind,  # type: ignore[arg-type]
        start_pads=(),
        end_pads=(),
        start_vias=(),
        end_vias=(),
        start_tracks=start_tracks,
        end_tracks=end_tracks,
    )


def _snapshot(
    second_end: tuple[int, int] = (0, 1_000_000),
    *,
    net: str = "DATA",
    second_kind: str = "segment",
    version: str = "10.0.5",
) -> PcbConnectivitySnapshot:
    first = _track(
        _TRACK_A,
        (0, 0),
        (1_000_000, 0),
        net=net,
        end_tracks=(_TRACK_B,),
    )
    second = _track(
        _TRACK_B,
        (1_000_000, 0),
        second_end,
        net=net,
        start_tracks=(_TRACK_A,),
        kind=second_kind,
    )
    return PcbConnectivitySnapshot(
        schema_version="8",
        board_sha256=_SHA,
        kicad_version=version,
        image=f"ghcr.io/kicad/kicad:{version}@sha256:{_SHA}",
        probe_sha256=_SHA,
        zones_refilled=True,
        pads=(),
        net_ties=(),
        zones=(),
        vias=(),
        access_probe_observations=(),
        access_probe_requests_sha256=None,
        tracks=(first, second),
        copper_layers=("F.Cu", "B.Cu"),
    )


def _evidence(snapshot: PcbConnectivitySnapshot, root: Path) -> PcbGeometrySourceEvidence:
    return PcbGeometrySourceEvidence(
        board_path="projects/controller/kicad/controller.kicad_pcb",
        board_sha256=_SHA,
        snapshot_relative_path="build/design-lint/track-angle-unmapped/snapshot.json",
        snapshot_path=root / "snapshot.json",
        snapshot_sha256=_SHA,
        probe_sha256=_SHA,
        snapshot=snapshot,
        command=CommandEvidence(
            argv=("docker", "run", "kicad"),
            started_utc="synthetic source-bound fixture",
            returncode=0,
        ),
        command_path=root / "native.command.json",
        command_sha256=_SHA,
    )


def _angle_map(net: str = "DATA") -> PcbTrackAngleMap:
    return PcbTrackAngleMap(
        basis="Synthetic independently reviewed track-angle scope",
        requirements=(
            PcbTrackAngleRequirement(
                id="data-angle",
                basis="Synthetic route review",
                net=net,
                rule_name="data-track-angle",
                minimum_degrees=90,
            ),
        ),
    )


def _enabled_policy(
    mode: str = "review", *, rule_id: DesignLintRuleId = ACUTE_RULE_ID
) -> DesignLintPolicy:
    return DesignLintPolicy(
        rules=(
            DesignLintRuleOverride(
                rule_id=rule_id,
                mode=mode,  # type: ignore[arg-type]
                reason="Synthetic route-angle review explicitly enables this cue",
            ),
        )
    )
