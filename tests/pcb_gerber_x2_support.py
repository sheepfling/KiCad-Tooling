"""Shared constructors for tooling-owned X2 release-evidence fixtures."""

from __future__ import annotations

from collections.abc import Sequence
from hashlib import sha256
from pathlib import Path

from kicad_tooling.hwrepo.pcb_connectivity_observations import (
    PcbPadConnectivityObservation,
    PcbViaObservation,
)
from kicad_tooling.hwrepo.pcb_gerber_x2_excellon import (
    PlatedDrillEvidence,
    read_full_stack_plated_drill,
    read_plated_drill,
)
from kicad_tooling.hwrepo.pcb_gerber_x2_feature_geometry import read_x2_copper_layer
from kicad_tooling.hwrepo.pcb_gerber_x2_ipc356 import Ipc356Contact, read_ipc356_contacts
from kicad_tooling.hwrepo.pcb_gerber_x2_models import PcbGerberX2NetTieAuthorization
from kicad_tooling.hwrepo.pcb_gerber_x2_release_inputs import (
    PcbGerberX2ReleaseArtifact,
    PcbGerberX2ReleaseCopperLayer,
    PcbGerberX2ReleaseInputs,
)
from kicad_tooling.hwrepo.pcb_return_path_models import PcbReturnDomainRequirement
from kicad_tooling.hwrepo.project_configuration_identity_models import (
    ProjectConfigurationFileIdentity,
    ProjectConfigurationIdentity,
)

SYNTHETIC_IMAGE = (
    "ghcr.io/kicad/kicad:10.0.5@sha256:"
    "fdcfa0e8d41f640d16edfb28e027fe8862ab31af9e45dcacbc662cec5c916e4c"
)


def _configuration_identity() -> ProjectConfigurationIdentity:
    return ProjectConfigurationIdentity(
        project_id="synthetic",
        toolchain_id="kicad-10",
        project_manifest=ProjectConfigurationFileIdentity(
            path="projects/synthetic/project.json", sha256="1" * 64
        ),
        checks_contract=ProjectConfigurationFileIdentity(
            path="projects/synthetic/tests/contract.json", sha256="2" * 64
        ),
        toolchains_catalog=ProjectConfigurationFileIdentity(
            path="config/toolchains.json", sha256="3" * 64
        ),
    )


def _artifact(path: Path) -> PcbGerberX2ReleaseArtifact:
    return PcbGerberX2ReleaseArtifact(path, sha256(path.read_bytes()).hexdigest())


def _file_function(index: int, count: int) -> tuple[str, str, str]:
    side = "Top" if index == 0 else "Bot" if index == count - 1 else "Inr"
    return ("Copper", f"L{index + 1}", side)


def release_inputs_from_fixture(
    fixture_root: Path,
    copper_files: Sequence[tuple[str, Path]],
    plated_drill_path: Path | None = None,
    return_domains: tuple[PcbReturnDomainRequirement, ...] = (),
    ipc_d356_path: Path | None = None,
) -> PcbGerberX2ReleaseInputs:
    """Create exact digest-bound release records from a synthetic export fixture."""
    if len(copper_files) < 2:
        raise ValueError("Synthetic release fixtures need at least two copper layers")
    board_sha = sha256((fixture_root / "synthetic.kicad_pcb").read_bytes()).hexdigest()
    identity = _configuration_identity()
    copper_stack = tuple(name for name, _ in copper_files)
    authorization = PcbGerberX2NetTieAuthorization(
        project_id="synthetic",
        toolchain_id="kicad-10",
        source_commit="a" * 40,
        project_configuration_identity=identity,
        requirements_sha256="d" * 64,
        board_sha256=board_sha,
        native_snapshot_sha256="e" * 64,
        native_command_sha256="f" * 64,
        probe_sha256="b" * 64,
        kicad_version="10.0.5",
        image=SYNTHETIC_IMAGE,
        copper_layers=copper_stack,
        native_vias=tuple(
            PcbViaObservation(
                id=sha256(f"{board_sha}:{x_mm}:{y_mm}".encode("ascii")).hexdigest(),
                net="RETURN_A",
                x_nm=x_mm * 1_000_000,
                y_nm=10_000_000,
                start_layer=copper_stack[0],
                end_layer=copper_stack[-1],
                diameter_nm=600_000,
                drill_nm=300_000,
                kind="through",
                multiplicity=1,
            )
            for x_mm, y_mm in ((12, 10), (18, 10))
        ),
        native_pads=tuple(
            PcbPadConnectivityObservation(
                pad=f"{reference}.1",
                net="RETURN_B",
                footprint="Synthetic:ReturnThroughHole",
                dnp=False,
                connected_pads=(f"{reference}.1",),
                connected_zones=(),
                connected_islands=(),
                positions_nm=((x * 1_000_000, 20_000_000),),
            )
            for reference, x in (("J5", 25), ("J6", 28))
        ),
        return_domains=return_domains,
    )
    copper_layers = tuple(
        PcbGerberX2ReleaseCopperLayer(
            name,
            _artifact(path),
            read_x2_copper_layer(path, _file_function(index, len(copper_files))),
        )
        for index, (name, path) in enumerate(copper_files)
    )
    pth_path = plated_drill_path or fixture_root / "synthetic-PTH.drl"
    return PcbGerberX2ReleaseInputs(
        export_report_sha256=sha256(
            f"synthetic verified export report:{board_sha}".encode("ascii")
        ).hexdigest(),
        source_commit=authorization.source_commit,
        project_configuration_identity=identity,
        board_sha256=board_sha,
        authorization=authorization,
        copper_layers=copper_layers,
        plated_drill=_artifact(pth_path),
        nonplated_drill=_artifact(fixture_root / "synthetic-NPTH.drl"),
        ipc_d356=_artifact(ipc_d356_path or fixture_root / "board.d356"),
    )


def topology_fixture_evidence(
    fixture_root: Path,
    copper_files: Sequence[tuple[str, Path]],
) -> tuple[PcbGerberX2ReleaseInputs, tuple[PlatedDrillEvidence, ...], tuple[Ipc356Contact, ...]]:
    """Parse the checked-in source-bound drill and contact controls once for topology tests."""
    inputs = release_inputs_from_fixture(fixture_root, copper_files)
    copper_layer_count = len(inputs.copper_layers)
    drills = (
        read_full_stack_plated_drill(inputs.plated_drill.path, copper_layer_count),
        *(
            read_plated_drill(item.path, copper_layer_count)
            for item in inputs.partial_plated_drills
        ),
    )
    contacts = read_ipc356_contacts(fixture_root / "board.d356").contacts
    return inputs, drills, contacts
