"""Synthetic GLB inputs shared by assembly-clearance regression suites."""

from __future__ import annotations

import json
import struct
from pathlib import Path

from kicad_tooling.hwrepo.assembly_clearance_models import (
    AssemblyClearanceContract,
    AssemblyFreeSpaceBox,
)
from kicad_tooling.hwrepo.contracts import write_model
from kicad_tooling.hwrepo.evidence import digest

BOARD = Path(__file__).parent / "fixtures/three_d_board.glb"
ENCLOSURE = Path(__file__).parent / "fixtures/three_d_enclosure.glb"


def _box(*, x_max: float = -0.010, z_max: float = -0.001) -> AssemblyFreeSpaceBox:
    return AssemblyFreeSpaceBox(
        lower=(-0.014, 0.003, -0.003),
        upper=(x_max, 0.005, z_max),
        basis="Reviewed rectangular free space for the synthetic enclosure fixture",
    )


def _contract(root: Path, island: Path, placement: Path, box: AssemblyFreeSpaceBox) -> Path:
    path = island / "docs/assembly-clearance.json"
    write_model(
        path,
        AssemblyClearanceContract(
            project_id="controller",
            placement_contract_sha256=digest(placement),
            free_space=box,
            required_margin_mm=0.4,
        ),
    )
    return path


def _edited_board_glb(tmp_path: Path, change: str) -> Path:
    content = BOARD.read_bytes()
    json_length = struct.unpack_from("<I", content, 12)[0]
    document = json.loads(content[20 : 20 + json_length])
    binary = bytearray(content[28 + json_length :])
    if change == "translated":
        document["nodes"][0]["translation"] = [3, 4, 5]
    elif change == "unreferenced":
        struct.pack_into("<6H", binary, 48, 0, 1, 2, 0, 1, 2)
    elif change == "sparse":
        document["accessors"][0]["sparse"] = {"count": 1}
    elif change == "buffer_extension":
        document["bufferViews"][0]["extensions"] = {"EXT_meshopt_compression": {}}
    else:
        raise AssertionError(change)
    payload = json.dumps(document, separators=(",", ":")).encode("utf-8")
    payload += b" " * (-len(payload) % 4)
    result = (
        struct.pack("<4sII", b"glTF", 2, 12 + 8 + len(payload) + 8 + len(binary))
        + struct.pack("<I4s", len(payload), b"JSON")
        + payload
        + struct.pack("<I4s", len(binary), b"BIN\0")
        + binary
    )
    path = tmp_path / f"{change}.glb"
    path.write_bytes(result)
    return path
