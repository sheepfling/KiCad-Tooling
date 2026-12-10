"""Source-bound PCB snapshot controls for authored power-tree view tests."""

from __future__ import annotations

from datetime import UTC, datetime
from pathlib import Path
from typing import Literal

from kicad_tooling.hwrepo.command_evidence_models import CommandEvidence
from kicad_tooling.hwrepo.contract_coach import pinned_image
from kicad_tooling.hwrepo.contracts import read_model, repo_path, write_model
from kicad_tooling.hwrepo.electrical import selected_config
from kicad_tooling.hwrepo.electrical_report_models import ElectricalAnalysisReport
from kicad_tooling.hwrepo.evidence import digest
from kicad_tooling.hwrepo.pcb_connectivity_observations import PcbPadConnectivityObservation
from kicad_tooling.hwrepo.pcb_connectivity_snapshot import PcbConnectivitySnapshot
from kicad_tooling.hwrepo.pcb_return_path_capture import native_probe_source
from tests.electrical_simulation_support import PROJECT


def attach_power_tree_board_snapshot(
    root: Path,
    receipt: Path,
    *,
    connected: bool = True,
    fault: Literal["missing", "wrong-net", "dnp", "wrong-footprint"] | None = None,
) -> None:
    """Add a disposable PCB snapshot whose command and board identities are checked."""
    config = selected_config(root, PROJECT)
    board = repo_path(root, config.project).with_suffix(".kicad_pcb")
    directory = receipt.parent / "pcb-connectivity"
    directory.mkdir()
    probe = directory / "native_pcb_probe.py"
    probe.write_text(native_probe_source(), encoding="utf-8")
    refs = ("J40.1", "J41.1", "U40.1", "U41.1", "C40.1")
    expected_footprints = {
        "J40.1": "Connector_BarrelJack:BarrelJack_Horizontal",
        "J41.1": "Connector_Generic:Conn_01x02",
        "U40.1": "Package_SO:SOIC-8",
        "U41.1": "Package_SOT:SOT-23-5",
        "C40.1": "Synthetic:TestPart",
    }
    present_refs = tuple(item for item in refs if not (fault == "missing" and item == "J40.1"))
    if fault == "wrong-net":
        groups = (("J40.1",), tuple(item for item in present_refs if item != "J40.1"))
    elif connected:
        groups = (present_refs,)
    else:
        groups = (
            tuple(item for item in present_refs if item.startswith(("J40.", "J41."))),
            tuple(item for item in present_refs if not item.startswith(("J40.", "J41."))),
        )
    pads = []
    for reference in present_refs:
        group = next(group for group in groups if reference in group)
        net = "OTHER_NET" if fault == "wrong-net" and reference == "J40.1" else "VIN_IN"
        footprint = (
            "Synthetic:DifferentPart"
            if fault == "wrong-footprint" and reference == "J40.1"
            else expected_footprints[reference]
        )
        pads.append(
            PcbPadConnectivityObservation(
                pad=reference,
                net=net,
                footprint=footprint,
                dnp=fault == "dnp" and reference == "J40.1",
                connected_pads=tuple(group),
                connected_zones=(),
                connected_islands=(),
                positions_nm=((refs.index(reference) * 2_000_000, 0),),
            )
        )
    snapshot = PcbConnectivitySnapshot(
        schema_version="2",
        board_sha256=digest(board),
        kicad_version=config.kicad_version,
        image=pinned_image(config.image),
        probe_sha256=digest(probe),
        zones_refilled=True,
        pads=tuple(pads),
        net_ties=(),
        zones=(),
    )
    snapshot_path = directory / "snapshot.json"
    write_model(snapshot_path, snapshot)
    command = CommandEvidence(
        argv=(
            "docker",
            "run",
            "--rm",
            "--platform",
            "linux/amd64",
            "--network",
            "none",
            "--read-only",
            "--tmpfs",
            "/tmp:rw,nosuid,nodev,size=64m",
            "-v",
            f"{root}:/work:ro",
            "-v",
            f"{directory}:/output:rw",
            "-w",
            "/work",
            "--entrypoint",
            "/usr/bin/python3",
            pinned_image(config.image),
            "-I",
            "-B",
            "/output/native_pcb_probe.py",
            "/work/" + Path(config.project).with_suffix(".kicad_pcb").as_posix(),
            "/output/snapshot.json",
        ),
        started_utc=datetime.now(UTC).isoformat(),
        returncode=0,
    )
    command_path = directory / "native.command.json"
    write_model(command_path, command)
    report = read_model(receipt, ElectricalAnalysisReport)
    artifacts = dict(report.artifacts_sha256)
    artifacts.update(
        {
            path.relative_to(receipt.parent).as_posix(): digest(path)
            for path in (probe, snapshot_path, command_path)
        }
    )
    write_model(
        receipt,
        report.model_copy(
            update={"artifacts_sha256": artifacts, "commands": {"pcb-connectivity": command}}
        ),
    )
