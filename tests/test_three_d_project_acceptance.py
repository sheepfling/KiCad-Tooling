"""Opt-in CLI/MCP acceptance against project-owned PCBs and pinned renderers."""

from __future__ import annotations

import asyncio
import json
import os
import re
import struct
import subprocess
import sys
import uuid
from pathlib import Path

import pytest
from mcp import Client
from pydantic import JsonValue, TypeAdapter

from kicad_tooling.hwrepo.evidence import digest
from kicad_tooling.hwrepo.mcp_server import create_server
from kicad_tooling.hwrepo.three_d_models import THREE_D_VIEWS, ThreeDReport

pytestmark = [pytest.mark.native_kicad, pytest.mark.slow]

_PROJECT_CASES = (
    ("arduino-uno-status-led", "kicad-10.0.5", "10.0.5", frozenset({"J1", "R1", "D1"})),
    ("controller", "kicad-10.0.0", "10.0.0", frozenset({"R1", "R2"})),
    ("raspberry-pi-status-led", "kicad-10.0.5", "10.0.5", frozenset({"J1", "R1", "D1"})),
)

_GLB_JSON_VALUE = TypeAdapter[JsonValue](JsonValue)


def _glb_parts(path: Path) -> tuple[dict[str, JsonValue], tuple[tuple[bytes, bytes], ...]]:
    data = path.read_bytes()
    magic, version, length = struct.unpack_from("<4sII", data)
    assert magic == b"glTF" and version == 2 and length == len(data)
    position = 12
    json_chunk: dict[str, JsonValue] | None = None
    other_chunks: list[tuple[bytes, bytes]] = []
    while position < len(data):
        chunk_length, chunk_type = struct.unpack_from("<I4s", data, position)
        position += 8
        chunk = data[position : position + chunk_length]
        assert len(chunk) == chunk_length
        position += chunk_length
        if chunk_type == b"JSON":
            document = _GLB_JSON_VALUE.validate_json(chunk.rstrip(b" \x00"))
            if not isinstance(document, dict):
                raise AssertionError("GLB JSON chunk must have an object root")
            json_chunk = document
        else:
            other_chunks.append((chunk_type, chunk))
    assert position == len(data) and json_chunk is not None
    asset = json_chunk.get("asset", {})
    if not isinstance(asset, dict):
        raise TypeError("GLB asset must be an object")
    extras = asset.get("extras", {})
    if not isinstance(extras, dict):
        raise TypeError("GLB asset extras must be an object")
    extras.pop("generated_at", None)
    return json_chunk, tuple(other_chunks)


def _step_without_generated_time(path: Path) -> str:
    text = path.read_text(encoding="utf-8")
    normalized, count = re.subn(
        r"(?m)(FILE_NAME\('board\.step',')[^']+'", r"\1<generated-time>'", text, count=1
    )
    assert count == 1
    return normalized


def _assert_receipt_artifacts(root: Path, report: ThreeDReport) -> Path:
    output = Path(report.run_directory)
    assert output.is_relative_to(root / "build")
    for name, expected in report.artifacts_sha256.items():
        artifact = output / name
        assert artifact.is_file(), name
        assert digest(artifact) == expected, name
    expected_views = {f"{view}.png" for view in THREE_D_VIEWS}
    assert expected_views <= set(report.artifacts_sha256)
    return output


def _assert_pinned_image(root: Path, report: ThreeDReport) -> str:
    catalog = json.loads((root / "catalog/toolchains.json").read_text(encoding="utf-8"))
    toolchains = [item for item in catalog["toolchains"] if item["id"] == report.toolchain_id]
    assert len(toolchains) == 1
    expected_image = toolchains[0]["image"]
    observed_images = {
        argument
        for command in report.commands.values()
        for argument in command.argv
        if "@sha256:" in argument
    }
    assert observed_images == {expected_image}
    return expected_image


async def _mcp_export(root: Path, project_id: str, view_id: str) -> ThreeDReport:
    async with Client(
        create_server(root, allow_checks=True, allow_exports=True), mode="legacy"
    ) as client:
        result = await client.call_tool(
            "export_3d",
            {"project_id": project_id, "view_id": view_id, "runner": "container"},
        )
    assert not result.is_error, result.content
    assert result.structured_content is not None
    return ThreeDReport.model_validate_json(json.dumps(result.structured_content))


@pytest.mark.parametrize(
    ("project_id", "toolchain_id", "kicad_version", "references"), _PROJECT_CASES
)
def test_project_owned_cli_and_mcp_exports_match_scope_and_geometry(
    project_id: str,
    toolchain_id: str,
    kicad_version: str,
    references: frozenset[str],
) -> None:
    root_value = os.environ.get("KICAD_3D_ACCEPTANCE_ROOT")
    if not root_value:
        pytest.skip("Set KICAD_3D_ACCEPTANCE_ROOT to the public KiCad project checkout")
    root = Path(root_value).expanduser().resolve()
    assert (root / "catalog/projects.json").is_file()

    run_id = uuid.uuid4().hex[:12]
    cli_id = f"project-acceptance-cli-{run_id}"
    mcp_id = f"project-acceptance-mcp-{run_id}"
    cli_output = root / "build" / "3d" / cli_id
    tooling_root = Path(__file__).resolve().parents[1]
    cli = subprocess.run(
        (
            sys.executable,
            "-I",
            "-B",
            "-m",
            "kicad_tooling.visualize",
            "--root",
            str(root),
            "--project",
            project_id,
            "--runner",
            "container",
            "--output",
            str(cli_output),
            "--format",
            "json",
        ),
        cwd=tooling_root,
        capture_output=True,
        text=True,
        timeout=180,
        check=False,
    )
    assert cli.returncode == 0, cli.stderr[-4000:]
    cli_report = ThreeDReport.model_validate_json(cli.stdout)
    mcp_report = asyncio.run(_mcp_export(root, project_id, mcp_id))

    assert cli_report.status == mcp_report.status == "PASS"
    assert cli_report.build_authorized is mcp_report.build_authorized is False
    assert cli_report.project_id == mcp_report.project_id == project_id
    assert cli_report.runner == mcp_report.runner == "container"
    assert cli_report.kicad_version == mcp_report.kicad_version == kicad_version
    assert cli_report.toolchain_id == mcp_report.toolchain_id == toolchain_id
    assert cli_report.board == mcp_report.board
    assert cli_report.source_sha256 == mcp_report.source_sha256
    assert cli_report.models == mcp_report.models
    assert _assert_pinned_image(root, cli_report) == _assert_pinned_image(root, mcp_report)
    assert cli_report.models is not None and cli_report.models.status == "REVIEW"
    assert {item.reference for item in cli_report.models.footprints} == references
    assert {item.code for item in cli_report.models.findings} == {"MODEL_UNASSIGNED"}
    assert set(cli_report.artifacts_sha256) == set(mcp_report.artifacts_sha256)

    cli_dir = _assert_receipt_artifacts(root, cli_report)
    mcp_dir = _assert_receipt_artifacts(root, mcp_report)
    assert _glb_parts(cli_dir / "board.glb") == _glb_parts(mcp_dir / "board.glb")
    assert _step_without_generated_time(cli_dir / "board.step") == _step_without_generated_time(
        mcp_dir / "board.step"
    )

    for output in (cli_dir, mcp_dir):
        receipt_path = output / "visualization.json"
        assert receipt_path.is_file()
        assert ThreeDReport.model_validate_json(receipt_path.read_text(encoding="utf-8")) == (
            cli_report if output == cli_dir else mcp_report
        )
