"""Shared synthetic project and adapters for artifact parity tests."""

from __future__ import annotations

import asyncio
import hashlib
import json
import os
import subprocess
import sys
import zipfile
from collections.abc import Awaitable, Callable, Iterator
from functools import wraps
from pathlib import Path
from typing import ParamSpec, TypeVar

import pytest
from mcp import Client
from pydantic import BaseModel, JsonValue

from kicad_tooling.hwrepo.contracts import parse_model_text, read_model
from kicad_tooling.hwrepo.evidence import digest
from kicad_tooling.hwrepo.models import (
    CommandEvidence,
    PartsCatalog,
    ReleaseExportReport,
)
from tests import test_release_evidence, test_visualize
from tests.contract_coach_support import fake_executable

ModelT = TypeVar("ModelT", bound=BaseModel)
P = ParamSpec("P")


def run_async_test(function: Callable[P, Awaitable[None]]) -> Callable[P, None]:
    """Run an async parity scenario from the repository's synchronous pytest suite."""

    @wraps(function)
    def run(*args: P.args, **kwargs: P.kwargs) -> None:
        asyncio.run(function(*args, **kwargs))

    return run


class ArtifactParityContext:
    """A tooling-owned checkout and the CLI/MCP helpers used by parity tests."""

    def __init__(self, fixture: test_release_evidence.ReleaseEvidenceTests) -> None:
        self.fixture = fixture
        self.root = fixture.root
        self.base = fixture.parent

    async def cli_process(self, module: str, *arguments: str) -> subprocess.CompletedProcess[str]:
        return await asyncio.to_thread(
            subprocess.run,
            (
                sys.executable,
                "-B",
                "-m",
                module,
                "--root",
                str(self.root),
                *arguments,
                "--format",
                "json",
            ),
            cwd=self.base,
            env=os.environ.copy(),
            text=True,
            capture_output=True,
            check=False,
            timeout=60,
        )

    async def cli(
        self,
        module: str,
        model: type[ModelT],
        *arguments: str,
        expected_exit: int = 0,
    ) -> ModelT:
        result = await self.cli_process(module, *arguments)
        assert result.returncode == expected_exit, result.stderr + result.stdout
        return parse_model_text(result.stdout, model)

    @staticmethod
    async def call(
        client: Client,
        name: str,
        model: type[ModelT],
        arguments: dict[str, JsonValue],
    ) -> ModelT:
        result = await client.call_tool(name, arguments)
        assert not result.is_error, result.content
        assert result.structured_content is not None
        return model.model_validate_json(json.dumps(result.structured_content))

    @staticmethod
    def semantic(report: BaseModel, output: Path) -> JsonValue:
        """Normalize one known output directory and command start timestamps."""

        def normalize(value: JsonValue, field: str | None = None) -> JsonValue:
            if isinstance(value, dict):
                return {key: normalize(item, key) for key, item in value.items()}
            if isinstance(value, list):
                return [normalize(item) for item in value]
            if isinstance(value, str):
                return (
                    "<command-start>"
                    if field == "started_utc"
                    else value.replace(str(output), "<output>")
                )
            return value

        return normalize(report.model_dump(mode="json"))

    @staticmethod
    def archive_members(archive: Path) -> dict[str, bytes]:
        with zipfile.ZipFile(archive) as opened:
            return {name: opened.read(name) for name in opened.namelist()}

    @staticmethod
    def archive_metadata(archive: Path) -> tuple[bytes, dict[str, tuple[object, ...]]]:
        # Date/time is the sole permitted ZIP metadata difference. The archive
        # comment and every content/encoding/permission field stay comparable.
        with zipfile.ZipFile(archive) as opened:
            return opened.comment, {
                item.filename: (
                    item.compress_type,
                    item.compress_size,
                    item.file_size,
                    item.CRC,
                    item.create_system,
                    item.create_version,
                    item.extract_version,
                    item.flag_bits,
                    item.internal_attr,
                    item.external_attr,
                    item.extra,
                    item.comment,
                )
                for item in opened.infolist()
            }

    def native_executable(self) -> Path:
        """Create a fake KiCad subprocess outside the tooling checkout."""
        binary = self.base / "native-bin"
        binary.mkdir()
        part = read_model(self.root / "catalog/parts.json", PartsCatalog).parts[0].id
        script = f"""import os
import sys
from pathlib import Path
args = sys.argv[1:]
if args == ["version"]:
    print("10.0.5")
    raise SystemExit(0)
if "-o" in args:
    destination = Path(args[args.index("-o") + 1])
    payloads = {{".png": {test_visualize.PNG!r}, ".step": {test_visualize.STEP!r},
                ".glb": {test_visualize.GLB!r}}}
    payload = payloads[destination.suffix]
    if os.environ.get("PARITY_INVALID_IMAGE") == "1" and destination.name == "top.png":
        payload = b"synthetic-invalid-image"
    destination.write_bytes(payload)
    raise SystemExit(0)
output = Path(args[args.index("--output") + 1])
kind = args[2]
if kind == "gerbers" and os.environ.get("PARITY_MUTATE_SOURCE") == "1":
    board = Path(args[-1])
    board.write_bytes(board.read_bytes() + b"\\n")
if kind == "gerbers" and os.environ.get("PARITY_FAILED_EXPORT") == "1":
    print("Synthetic Gerber command failure", file=sys.stderr)
    raise SystemExit(17)
if kind == "gerbers":
    (output / "board.gbr").write_text("Synthetic parity Gerber\\n")
elif kind == "drill":
    (output / "board.drl").write_text("Synthetic parity drill\\n")
elif kind == "pos":
    output.write_text("Ref,PosX,PosY\\nR1,0,0\\n")
elif kind == "pdf":
    output.write_bytes(b"%PDF-1.5\\nSynthetic parity review packet\\n")
elif kind == "stats":
    output.write_text("{{}}\\n")
elif kind in {{"odb", "ipc2581"}}:
    import zipfile
    with zipfile.ZipFile(output, "w") as archive:
        archive.writestr(zipfile.ZipInfo("synthetic.txt"), "Synthetic supplier output")
elif kind == "ipcd356":
    output.write_text("Synthetic IPC-D-356\\n")
elif kind == "bom":
    output.write_text("Reference,Value,Footprint,PartID,DNP\\n"
                      "R1,1k,Resistor_SMD:R_0805_2012Metric,{part},\\n")
else:
    raise SystemExit("Unexpected synthetic KiCad command: " + repr(args))
"""
        return fake_executable(binary / "kicad-cli", script)

    def configure_variants(self) -> None:
        project = self.root / test_visualize.BOARD.replace(".kicad_pcb", ".kicad_pro")
        data = json.loads(project.read_text())
        data.setdefault("schematic", {})["variants"] = [{"name": "Pilot A"}, {"name": "Pilot B"}]
        project.write_text(json.dumps(data), encoding="utf-8")
        manifest = project.parent.parent / "project.json"
        data = json.loads(manifest.read_text())
        data["release_exports"]["assembly_variant"] = "Pilot A"
        data["release_exports"]["supplier_formats"] = ["odb", "ipc2581", "ipcd356"]
        manifest.write_text(json.dumps(data), encoding="utf-8")
        self.fixture.git(
            "-c",
            "user.name=Test fixture",
            "-c",
            "user.email=fixture@example.invalid",
            "commit",
            "-qam",
            "Synthetic variant configuration",
        )

    def export_semantic(self, report: ReleaseExportReport, directory: Path) -> JsonValue:
        artifact_hashes: dict[str, str] = {}
        for name, expected in report.artifacts_sha256.items():
            path = directory / name
            assert digest(path) == expected
            if name.endswith(".command.json"):
                # Log hashes include output paths/start times. Compare canonical
                # content while validating each real file hash above.
                command = read_model(path, CommandEvidence)
                content = json.dumps(self.semantic(command, directory), sort_keys=True).encode()
                artifact_hashes[name] = hashlib.sha256(content).hexdigest()
            else:
                artifact_hashes[name] = expected
        data = self.semantic(report, directory)
        assert isinstance(data, dict)
        data["artifacts_sha256"] = artifact_hashes
        return data


@pytest.fixture(name="artifact_parity")
def artifact_parity() -> Iterator[ArtifactParityContext]:
    fixture = test_release_evidence.ReleaseEvidenceTests()
    fixture.setUp()
    try:
        yield ArtifactParityContext(fixture)
    finally:
        fixture.doCleanups()
