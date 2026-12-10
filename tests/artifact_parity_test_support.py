"""Actual CLI/MCP artifact parity with explicitly synthetic native payloads.

The external fake KiCad executable exercises command adapters and file handling;
its tiny payloads establish no physical, geometry or manufacturing validity.
"""

from __future__ import annotations

import asyncio
import hashlib
import json
import os
import subprocess
import sys
import unittest
import zipfile
from pathlib import Path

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


class ArtifactParitySupport(unittest.IsolatedAsyncioTestCase):
    def setUp(self) -> None:
        fixture = test_release_evidence.ReleaseEvidenceTests()
        fixture.setUp()
        self.addCleanup(fixture.doCleanups)
        self.fixture = fixture
        self.root = fixture.root
        self.base = fixture.parent

    async def cli_process(self, module, *arguments):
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

    async def cli(self, module, model, *arguments, expected_exit=0):
        result = await self.cli_process(module, *arguments)
        self.assertEqual(result.returncode, expected_exit, result.stderr + result.stdout)
        return parse_model_text(result.stdout, model)

    async def call(self, client, name, model, arguments):
        result = await client.call_tool(name, arguments)
        self.assertFalse(result.is_error, result.content)
        self.assertIsNotNone(result.structured_content)
        return model.model_validate_json(json.dumps(result.structured_content))

    @staticmethod
    def semantic(report: BaseModel, output: Path):
        """Normalize only one known output directory and command start timestamps."""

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
    def archive_members(archive: Path):
        with zipfile.ZipFile(archive) as opened:
            return {name: opened.read(name) for name in opened.namelist()}

    @staticmethod
    def archive_metadata(archive: Path):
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
        """Create a subprocess fixture outside the committed source checkout."""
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

    def export_semantic(self, report: ReleaseExportReport, directory: Path):
        artifact_hashes = {}
        for name, expected in report.artifacts_sha256.items():
            path = directory / name
            self.assertEqual(digest(path), expected)
            if name.endswith(".command.json"):
                command = read_model(path, CommandEvidence)
                content = json.dumps(self.semantic(command, directory), sort_keys=True).encode()
                artifact_hashes[name] = hashlib.sha256(content).hexdigest()
            else:
                artifact_hashes[name] = expected
        data = self.semantic(report, directory)
        data["artifacts_sha256"] = artifact_hashes
        return data
