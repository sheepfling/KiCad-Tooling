"""Native KiCad distinguishes coincident physical pads from one pad."""

import hashlib
import os
from pathlib import Path

import pytest

from kicad_tooling.hwrepo.pcb_return_path_capture import capture_native_pcb_connectivity
from kicad_tooling.hwrepo.project_models import (
    ComponentIdentity,
    IgnoredChecks,
    PcbValidationContract,
    ProjectConfig,
    ProjectKind,
)
from tests.synthetic_design_lint_project import PINNED_NATIVE_KICAD_IMAGES

pytestmark = [
    pytest.mark.design_lint,
    pytest.mark.pcb_lint,
    pytest.mark.return_path_lint,
    pytest.mark.native_kicad,
    pytest.mark.slow,
    pytest.mark.skipif(
        os.environ.get("KICAD_RUN_NATIVE_PCB_FIXTURES") != "1",
        reason="Uses the pinned synthetic PCB fixture lane",
    ),
]

FIXTURES = Path(__file__).parent / "fixtures/design_lint/pcb-return-coincident"
HASHES = {
    "control": "0a625534d91ad4393938fbaf6ccffdb36e33819fe6721c757b8d05d27e70584b",
    "fault": "d4f62d85f33cec9fbe577fccd2c1f15d22e3f7aa8b560420b068cc9345b3dffb",
}


def _config(version: str, project: str) -> ProjectConfig:
    return ProjectConfig(
        schema_version="1",
        kind=ProjectKind.PCB,
        assurance_profile="training",
        not_for_manufacture=True,
        project_id="synthetic",
        component_identity=ComponentIdentity(required=False, part_ids=()),
        toolchain_id=f"kicad-{version}",
        kicad_version=version,
        image=PINNED_NATIVE_KICAD_IMAGES[version],
        project=project,
        source_roots=("kicad",),
        required_inputs=("kicad/board.kicad_pcb",),
        validation=PcbValidationContract(
            kind=ProjectKind.PCB,
            components={},
            nets={},
            expected_ignored_checks=IgnoredChecks(erc=(), drc=()),
        ),
    )


@pytest.mark.parametrize("version", tuple(PINNED_NATIVE_KICAD_IMAGES))
@pytest.mark.parametrize("case", ("control", "fault"))
def test_native_coincident_pad_count(tmp_path: Path, version: str, case: str) -> None:
    board = tmp_path / "kicad/board.kicad_pcb"
    board.parent.mkdir()
    source = (FIXTURES / f"{case}.kicad_pcb").read_bytes()
    assert hashlib.sha256(source).hexdigest() == HASHES[case]
    board.write_bytes(source)
    board.with_suffix(".kicad_pro").write_text("{}\n", encoding="utf-8")
    config = _config(version, "kicad/board.kicad_pro")
    command, snapshot = capture_native_pcb_connectivity(tmp_path, config, tmp_path / "build/probe")
    assert command.returncode == 0, command.stderr or command.error
    assert snapshot is not None
    pads = {pad.pad: pad for pad in snapshot.pads}
    assert pads["J1.1"].physical_count == (2 if case == "fault" else 1)
    assert len(pads["J1.1"].positions_nm) == 1
    assert pads["J2.1"].physical_count == 1


@pytest.mark.parametrize("version", tuple(PINNED_NATIVE_KICAD_IMAGES))
def test_native_bond_pad_nets(version: str, tmp_path: Path) -> None:
    from kicad_tooling.hwrepo.evidence import digest
    from kicad_tooling.hwrepo.pcb_return_path_capture import expected_probe_sha256
    from kicad_tooling.hwrepo.pcb_return_path_checks import pcb_return_path_checks
    from kicad_tooling.hwrepo.pcb_return_path_models import (
        PcbReturnBondRequirement,
        PcbReturnDomainRequirement,
        PcbReturnEndpointRequirement,
        PcbReturnPathsAnalysis,
    )

    board = tmp_path / "kicad/board.kicad_pcb"
    board.parent.mkdir()
    fixture = (
        Path(__file__).resolve().parents[1]
        / "kicad_tooling/hwrepo/fixtures/pcb-return-net-tie-connected.kicad_pcb"
    )
    board.write_bytes(fixture.read_bytes())
    board.with_suffix(".kicad_pro").write_text("{}\n", encoding="utf-8")
    config = _config(version, "kicad/board.kicad_pro")
    command, snapshot = capture_native_pcb_connectivity(tmp_path, config, tmp_path / "build/probe")
    assert command.returncode == 0, command.stderr or command.error
    assert snapshot is not None
    for expected in ("RETURN_B", "WRONG"):
        spec = PcbReturnPathsAnalysis(
            basis="Synthetic reviewed return",
            domains=(
                PcbReturnDomainRequirement(
                    id="return",
                    basis="Synthetic tie",
                    topology="bonded",
                    endpoints=tuple(
                        PcbReturnEndpointRequirement(
                            pad=f"J{n}.1", net=net, footprint="Synthetic:TestPad"
                        )
                        for n, net in ((1, "RETURN_A"), (2, "RETURN_B"))
                    ),
                    bonds=(
                        PcbReturnBondRequirement(
                            reference="NT1",
                            footprint="Synthetic:NetTie-2",
                            pad_groups=(("NT1.1", "NT1.2"),),
                            schematic_nets={"NT1.1": "RETURN_A", "NT1.2": expected},
                        ),
                    ),
                ),
            ),
        )
        checks = {
            row.id: row.status
            for row in pcb_return_path_checks(
                spec,
                snapshot,
                board_sha256=digest(board),
                kicad_version=version,
                image=config.image,
                probe_sha256=expected_probe_sha256(),
            )
        }
        assert checks["pcb-return-paths/return/bond-net/NT1.1"] == "PASS"
        assert checks["pcb-return-paths/return/bond-net/NT1.2"] == (
            "PASS" if expected == "RETURN_B" else "FAIL"
        )


@pytest.mark.parametrize("version", tuple(PINNED_NATIVE_KICAD_IMAGES))
@pytest.mark.parametrize("case", ("control", "fault", "partial"))
def test_native_direct_bond_contact(version: str, case: str, tmp_path: Path) -> None:
    import shutil

    from kicad_tooling.hwrepo.evidence import digest
    from kicad_tooling.hwrepo.pcb_return_bond_contact import return_bond_contact_check
    from kicad_tooling.hwrepo.pcb_return_path_capture import expected_probe_sha256
    from kicad_tooling.hwrepo.pcb_return_path_checks import pcb_return_path_checks
    from kicad_tooling.hwrepo.pcb_return_path_models import (
        PcbReturnBondRequirement,
        PcbReturnDomainRequirement,
        PcbReturnEndpointRequirement,
        PcbReturnPathsAnalysis,
    )

    source = (
        Path(__file__).parent / "fixtures/design_lint/pcb-return-bond-contact" / f"{case}.kicad_pcb"
    )
    assert (
        digest(source)
        == {
            "control": "56a9ce1d07051579217254a088e213acfe10002a94f848941e77851524c3f745",
            "fault": "dcbbb8831df3b127da7e1d86820665276875d4af42a66eb078340ec56d9dc455",
            "partial": "5d9c367c4a874b45e547408df5ba345d6b8fac27396e910aec5c62dda82dc111",
        }[case]
    )
    board = tmp_path / "kicad/board.kicad_pcb"
    board.parent.mkdir()
    shutil.copyfile(source, board)
    board.with_suffix(".kicad_pro").write_text("{}\n", encoding="utf-8")
    config = _config(version, "kicad/board.kicad_pro")
    command, observed = capture_native_pcb_connectivity(tmp_path, config, tmp_path / "build/probe")
    assert command.returncode == 0, command.stderr or command.error
    assert observed is not None
    bond = PcbReturnBondRequirement(
        reference="NT1",
        footprint="Synthetic:NetTie-2",
        pad_groups=(("NT1.1", "NT1.2", "NT1.3"),) if case == "partial" else (("NT1.1", "NT1.2"),),
        require_direct_pad_contact=True,
    )
    tie = next(item for item in observed.net_ties if item.reference == "NT1")
    if case == "partial":
        assert tie.direct_pad_contacts == (("NT1.1", "NT1.2"),)
    result = return_bond_contact_check("return", bond, tie, True)
    assert result.status == ("PASS" if case == "control" else "FAIL")
    spec = PcbReturnPathsAnalysis(
        basis="Synthetic direct bond",
        domains=(
            PcbReturnDomainRequirement(
                id="return",
                basis="Synthetic tie",
                topology="bonded",
                endpoints=tuple(
                    PcbReturnEndpointRequirement(
                        pad=f"J{n}.1", net=net, footprint="Synthetic:TestPad"
                    )
                    for n, net in ((1, "RETURN_A"), (2, "RETURN_B"))
                ),
                bonds=(bond,),
            ),
        ),
    )
    checks = {
        row.id: row.status
        for row in pcb_return_path_checks(
            spec,
            observed,
            board_sha256=digest(board),
            kicad_version=version,
            image=config.image,
            probe_sha256=expected_probe_sha256(),
        )
    }
    assert checks["pcb-return-paths/return/bond-contact/NT1"] == result.status
    assert checks["pcb-return-paths/return/connectivity"] == result.status
