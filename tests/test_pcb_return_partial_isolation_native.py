"""Pinned native PCB evidence retains witnessed isolation failures with missing pads."""

import hashlib
import os
from pathlib import Path

import pytest

from kicad_tooling.hwrepo.evidence import digest
from kicad_tooling.hwrepo.pcb_return_path_capture import (
    capture_native_pcb_connectivity,
    expected_probe_sha256,
)
from kicad_tooling.hwrepo.pcb_return_path_checks import pcb_return_path_checks
from kicad_tooling.hwrepo.pcb_return_path_models import (
    PcbReturnDomainRequirement,
    PcbReturnEndpointRequirement,
    PcbReturnPathsAnalysis,
)
from tests.pcb_return_native_support import native_pcb_return_config
from tests.synthetic_design_lint_project import PINNED_NATIVE_KICAD_IMAGES

pytestmark = [
    pytest.mark.design_lint,
    pytest.mark.pcb_lint,
    pytest.mark.return_path_lint,
    pytest.mark.native_kicad,
    pytest.mark.slow,
    pytest.mark.skipif(
        os.environ.get("KICAD_RUN_NATIVE_PCB_FIXTURES") != "1",
        reason="Uses pinned synthetic PCB fixtures",
    ),
]


@pytest.mark.parametrize("version", tuple(PINNED_NATIVE_KICAD_IMAGES))
@pytest.mark.parametrize("fixture", ("open", "shared-net", "bridged"))
def test_native_partial_isolation(tmp_path: Path, version: str, fixture: str) -> None:
    shared = fixture == "shared-net"
    bridged = fixture == "bridged"
    hashes = {
        "shared-net": "d152073a4006ff0aa3419cd5a2ae5a2ccb8f4987a4d6bff93bb69db67ffce39f",
        "open": "a5677bd980d589cc57805c958a8d8b4d61a648b2a1d1a31f0f13970decdf5e8b",
        "bridged": "df14ee718a74d9d5070cc67ae0748c57fbb1d444f127e8caeeb7f2081617c0cd",
    }
    source = (
        Path(__file__).resolve().parents[1]
        / f"kicad_tooling/hwrepo/fixtures/pcb-return-isolation-{fixture}.kicad_pcb"
    )
    assert hashlib.sha256(source.read_bytes()).hexdigest() == hashes[fixture]
    board = tmp_path / "kicad/board.kicad_pcb"
    board.parent.mkdir()
    board.write_bytes(source.read_bytes())
    board.with_suffix(".kicad_pro").write_text("{}\n", encoding="utf-8")
    config = native_pcb_return_config(version, "kicad/board.kicad_pro")
    command, snapshot = capture_native_pcb_connectivity(tmp_path, config, tmp_path / "build/probe")
    assert command.returncode == 0, command.stderr or command.error
    assert snapshot is not None
    net = "RETURN_A" if shared else "RETURN_B"
    domains = tuple(
        PcbReturnDomainRequirement(
            id=name,
            basis="Synthetic isolated return",
            topology="direct",
            endpoints=tuple(
                PcbReturnEndpointRequirement(pad=pad, net=expected, footprint="Synthetic:TestPad")
                for pad in pads
            ),
        )
        for name, pads, expected in (
            ("a", ("J1.1", "J5.1"), "RETURN_A"),
            ("b", (("J3.1" if shared else "J2.1"), "J6.1"), net),
        )
    )
    checks = {
        row.id: row.status
        for row in pcb_return_path_checks(
            PcbReturnPathsAnalysis(basis="Synthetic partial inventory", domains=domains),
            snapshot,
            board_sha256=digest(board),
            kicad_version=version,
            image=config.image,
            probe_sha256=expected_probe_sha256(),
        )
    }
    assert checks["pcb-return-paths/logical-isolation/a/b"] == ("FAIL" if shared else "NOT_RUN")
    assert checks["pcb-return-paths/isolation/a/b"] == ("FAIL" if shared or bridged else "NOT_RUN")
