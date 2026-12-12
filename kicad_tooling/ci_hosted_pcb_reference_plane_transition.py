"""Digest-pinned native fixture lane for mixed reference-net coverage."""

from __future__ import annotations

import shutil
import tempfile
from pathlib import Path

from .ci_hosted_support import HostedLog
from .hwrepo.electrical import selected_config
from .hwrepo.evidence import digest
from .hwrepo.pcb_connectivity_snapshot import PcbConnectivitySnapshot
from .hwrepo.pcb_reference_plane_models import (
    PcbReferencePlaneMap,
    PcbReferencePlaneRequirement,
)
from .hwrepo.pcb_reference_plane_transitions import pcb_reference_plane_transition_cases
from .hwrepo.pcb_reference_planes import pcb_reference_plane_entries
from .hwrepo.pcb_return_path_capture import (
    capture_native_pcb_connectivity,
    expected_probe_sha256,
    native_pcb_command_matches,
)
from .hwrepo.project_models import ProjectConfig


def pcb_reference_plane_transition_fixture_lane(
    root: Path, *, project: str, image: str, log: HostedLog
) -> None:
    """Verify exact native mixed-net coverage and a single-reference control."""
    root = root.resolve()
    config: ProjectConfig = selected_config(root, project)
    if config.image != image:
        raise ValueError(f"{project}: native fixture image differs from its reviewed toolchain")
    if config.kicad_version not in {"10.0.0", "10.0.5"}:
        raise ValueError(
            f"Reference-plane transition fixtures do not cover KiCad {config.kicad_version}"
        )
    fixture_root = Path(__file__).resolve().parent / "hwrepo/fixtures"
    scratch = Path(
        tempfile.mkdtemp(prefix=f"pcb-reference-transition-{project}-", dir=log.directory.resolve())
    )
    minimum_aggregate_coverage_um = 250
    requirement = PcbReferencePlaneRequirement(
        id="synthetic-data-reference-transition",
        basis="Synthetic mixed-plane route; 250 um is a fixture threshold only",
        signal_net="DATA",
        signal_layers=("F.Cu",),
        reference_net="GND",
        minimum_track_length_um=1,
        minimum_referenced_fraction=0.0,
        transition_minimum_aggregate_coverage_um=minimum_aggregate_coverage_um,
    )
    reference_map = PcbReferencePlaneMap(
        basis="Synthetic native reference-net transition fault/control",
        requirements=(requirement,),
    )
    fixture_names = {
        "control": "pcb-reference-narrow-void-control.kicad_pcb",
        "fault": "pcb-reference-net-transition-fault.kicad_pcb",
    }
    retained: dict[str, tuple[PcbConnectivitySnapshot, tuple[tuple[str, int, int], ...]]] = {}
    source_hashes: dict[str, str] = {}
    try:
        for case, fixture_name in fixture_names.items():
            relative_project = scratch.relative_to(root) / f"transition-{case}.kicad_pro"
            board = root / relative_project.with_suffix(".kicad_pcb")
            shutil.copyfile(fixture_root / fixture_name, board)
            source_hash = digest(board)
            source_hashes[case] = source_hash
            fixture_config = config.model_copy(update={"project": relative_project.as_posix()})
            retained_snapshot: PcbConnectivitySnapshot | None = None
            retained_cases: tuple[tuple[str, int, int], ...] | None = None
            for repeat in ("first", "repeat"):
                command, observed = capture_native_pcb_connectivity(
                    root, fixture_config, scratch / f"{case}-receipt-{repeat}"
                )
                if command.returncode != 0 or command.error is not None:
                    raise ValueError(
                        f"Native reference-transition {case} capture failed: "
                        f"{command.stderr or command.error}"
                    )
                if not native_pcb_command_matches(command, fixture_config) or observed is None:
                    raise ValueError(
                        "Reference-transition fixture did not use the pinned native probe"
                    )
                if (
                    observed.board_sha256 != source_hash
                    or observed.kicad_version != config.kicad_version
                    or observed.image != config.image
                    or observed.probe_sha256 != expected_probe_sha256()
                    or not observed.zones_refilled
                    or observed.copper_layers != ("F.Cu", "B.Cu")
                ):
                    raise ValueError("Reference-transition snapshot is not source and tool bound")
                entries = pcb_reference_plane_entries(reference_map, observed)
                if len(entries) != 1:
                    raise ValueError("Reference-transition map did not produce one coverage entry")
                transition_cases = pcb_reference_plane_transition_cases(entries[0])
                measurements = tuple(
                    (
                        item.alternate_reference_net,
                        item.expected_coverage_nm.numerator
                        // item.expected_coverage_nm.denominator,
                        item.alternate_coverage_nm.numerator
                        // item.alternate_coverage_nm.denominator,
                    )
                    for item in transition_cases
                    if item.alternate_reference_net is not None
                )
                threshold_nm = minimum_aggregate_coverage_um * 1000
                if case == "fault" and (
                    len(measurements) != 1
                    or measurements[0][0] != "+3V3"
                    or measurements[0][1] < threshold_nm
                    or measurements[0][2] < threshold_nm
                ):
                    raise ValueError(f"Native mixed-net fault was not detected: {transition_cases}")
                if case == "control" and transition_cases:
                    raise ValueError(
                        f"Single-reference native control was not quiet: {transition_cases}"
                    )
                if retained_snapshot is None:
                    retained_snapshot, retained_cases = observed, measurements
                elif retained_snapshot != observed or retained_cases != measurements:
                    raise ValueError(f"Repeated native transition {case} evidence changed")
            if retained_cases is None:
                raise ValueError(f"Native reference-transition {case} evidence was not retained")
            retained[case] = (retained_snapshot, retained_cases)
        control, fault = retained["control"], retained["fault"]
        if control[0].kicad_version != fault[0].kicad_version:
            raise ValueError("Native reference-transition fault/control versions differ")
        log.event(
            "pcb-reference-plane-fixture/net-transition",
            "PASS",
            project=project,
            kicad_version=config.kicad_version,
            control_fixture_sha256=source_hashes["control"],
            fault_fixture_sha256=source_hashes["fault"],
            minimum_aggregate_coverage_um=minimum_aggregate_coverage_um,
            control_transition_cases=len(control[1]),
            fault_transition_cases=len(fault[1]),
            expected_net_coverage_nm=fault[1][0][1],
            alternate_net=fault[1][0][0],
            alternate_net_coverage_nm=fault[1][0][2],
            repeatable="true",
        )
    except Exception as exc:
        log.event(
            "pcb-reference-plane-fixture/net-transition",
            "FAIL",
            project=project,
            kicad_version=config.kicad_version,
            error=str(exc),
        )
        raise
