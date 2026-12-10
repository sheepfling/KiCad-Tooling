"""Shared harness and small fixture readers for CLI/MCP parity suites."""

from __future__ import annotations

import asyncio
import json
import os
import re
import shutil
import subprocess
import sys
import tempfile
import unittest
from collections.abc import Container, Mapping
from contextlib import AbstractContextManager
from pathlib import Path
from typing import NoReturn, TypeVar, overload

from mcp import Client
from pydantic import BaseModel, JsonValue, TypeAdapter

from kicad_tooling.hwrepo.contracts import (
    parse_model_text,
    read_model,
    write_model,
)
from kicad_tooling.hwrepo.design_lint_reconciliation import (
    normalize_per_run_pcb_geometry_snapshot_path,
)
from kicad_tooling.hwrepo.evidence import digest
from kicad_tooling.hwrepo.models import (
    CheckEvidence,
    ComponentIdentity,
    ConnectorInventoryReview,
    DesignLintPolicy,
    DesignLintReport,
    DesignLintRuleOverride,
    PartRecord,
    PartsCatalog,
    PartStatus,
    ProjectKind,
    ProjectManifest,
    ProjectTestContract,
    ValidationSummary,
)
from kicad_tooling.hwrepo.project_configuration_sources import (
    capture_project_configuration_by_manifest,
)
from kicad_tooling.validate import hashes
from tests import test_parts_workflow as native_fixture
from tests.json_types import JsonObject
from tests.support import (
    initialize_git,
    reference_root,
)

McpParityModel = TypeVar("McpParityModel", bound=BaseModel)


def parity_workspace(base: Path) -> tuple[Path, Path, Path]:
    root = base / "repository"
    shutil.copytree(
        reference_root(),
        root,
        ignore=shutil.ignore_patterns(".git", "build", "__pycache__"),
    )
    manifest_path = root / "examples/projects/controller/project.json"
    manifest = read_model(manifest_path, ProjectManifest)
    write_model(
        manifest_path,
        manifest.model_copy(
            update={
                "connector_inventory_review": ConnectorInventoryReview(
                    basis="Synthetic parity fixture reviewed the complete schematic interface inventory"
                )
            }
        ),
    )
    island = root / "examples/projects/controller"
    contract_path = island / "tests/contract.json"
    contract = read_model(contract_path, ProjectTestContract)
    write_model(
        contract_path,
        contract.model_copy(
            update={
                "design_lint": parity_design_lint_policy(contract.design_lint or DesignLintPolicy())
            }
        ),
    )
    initialize_git(root)
    incoming = root / "build/incoming/Incoming board.kicad_pro"
    incoming.parent.mkdir(parents=True)
    incoming.write_text("{}", encoding="utf-8")
    incoming.with_suffix(".kicad_sch").write_text("(kicad_sch)", encoding="utf-8")
    incoming.with_suffix(".kicad_pcb").write_text("(kicad_pcb)", encoding="utf-8")
    return root, island, incoming


def parity_design_lint_policy(policy: DesignLintPolicy) -> DesignLintPolicy:
    """Keep unrelated native PCB inventory capture out of synthetic parity cases."""
    native_rules = (
        "pcb.schematic_component_inventory",
        "pcb.schematic_pcb_dnp_mismatch",
        "pcb.schematic_pcb_value_mismatch",
        "pcb.schematic_pcb_pad_net_mismatch",
    )
    overrides = {item.rule_id: item for item in policy.rules}
    inventory_override = overrides.get("pcb.schematic_component_inventory")
    if inventory_override is not None and inventory_override.mode != "off":
        return policy
    additions: list[DesignLintRuleOverride] = []
    for rule_id in native_rules:
        if rule_id not in overrides:
            additions.append(
                DesignLintRuleOverride(
                    rule_id=rule_id,
                    mode="off",
                    reason="Synthetic parity fixture has no native PCB inventory snapshot evidence",
                )
            )
    return policy.model_copy(update={"rules": (*policy.rules, *additions)})


async def parity_cli_process(
    base: Path, root: Path, module: str, *arguments: str
) -> subprocess.CompletedProcess[str]:
    # A foreign cwd proves --root rather than process cwd selects the board.
    return await asyncio.to_thread(
        subprocess.run,
        (
            sys.executable,
            "-I",
            "-B",
            "-m",
            module,
            "--root",
            str(root),
            *arguments,
            "--format",
            "json",
        ),
        cwd=base,
        env=os.environ.copy(),
        text=True,
        capture_output=True,
        check=False,
        timeout=60,
    )


def parity_native_evidence(root: Path, island: Path) -> Path:
    """Retain a valid netlist whose independent electrical check explicitly failed."""
    manifest_path = island / "project.json"
    manifest = read_model(manifest_path, ProjectManifest)
    write_model(
        manifest_path,
        manifest.model_copy(
            update={
                "component_identity": ComponentIdentity(required=True, part_ids=("resistor-1k",)),
            }
        ),
    )
    write_model(
        root / "catalog/parts.json",
        PartsCatalog(
            schema_version="0.1",
            parts=(
                PartRecord(
                    id="resistor-1k",
                    revision="A",
                    description="Synthetic parity-test identity",
                    part_class="resistor",
                    unit="each",
                    manufacturer="Vishay",
                    mpn="MRS25000C1001FCT00",
                    datasheet_url="https://example.invalid/test-only",
                    lifecycle="active",
                    status=PartStatus.APPROVED,
                ),
            ),
        ),
    )
    configuration_sources = capture_project_configuration_by_manifest(root, manifest_path)
    config = configuration_sources.config
    directory = root / "build/native/controller"
    directory.mkdir(parents=True)
    (directory / "netlist.xml").write_text(native_fixture.NETLIST, encoding="utf-8")
    write_model(directory / "netlist.command.json", native_fixture.command())
    current = hashes(root, config.source_roots)
    write_model(
        directory / "summary.json",
        ValidationSummary(
            timestamp_utc="2026-09-24T00:00:00+00:00",
            checked_commit="LOCAL_UNBOUND",
            project_id="controller",
            project_kind=ProjectKind.PCB,
            toolchains_catalog_source=configuration_sources.toolchains_catalog_source,
            checks={
                "source_scope": CheckEvidence(status="PASS", source_hashes=current),
                "source_unchanged": CheckEvidence(status="PASS", source_hashes=current),
                "project_configuration_sources": CheckEvidence(
                    status="PASS",
                    files=tuple(configuration_sources.source_hashes),
                    source_hashes=configuration_sources.source_hashes,
                ),
                "toolchain": CheckEvidence(
                    status="PASS", observed_version=config.kicad_version, image=config.image
                ),
                "netlist": CheckEvidence(
                    status="FAIL", returncode=0, error="Independent electrical contract differs"
                ),
            },
            status="FAIL",
            artifacts_sha256={
                "netlist.xml": digest(directory / "netlist.xml"),
                "netlist.command.json": digest(directory / "netlist.command.json"),
            },
        ),
    )
    return directory / "summary.json"


class McpParityHarness:
    def __init__(self) -> None:
        self._assertions = unittest.TestCase()
        self.temporary: tempfile.TemporaryDirectory[str] | None = None
        self.base: Path
        self.root: Path
        self.island: Path
        self.incoming: Path

    def assertEqual(self, first: object, second: object, msg: object | None = None) -> None:
        if isinstance(first, DesignLintReport) and isinstance(second, DesignLintReport):
            first = semantic_design_lint_report(first)
            second = semantic_design_lint_report(second)
        self._assertions.assertEqual(first, second, msg=None if msg is None else str(msg))

    def assertNotEqual(self, first: object, second: object, msg: str | None = None) -> None:
        self._assertions.assertNotEqual(first, second, msg=msg)

    def assertGreaterEqual(self, first: int, second: int, msg: str | None = None) -> None:
        self._assertions.assertGreaterEqual(first, second, msg=msg)

    def assertAlmostEqual(
        self,
        first: float,
        second: float,
        places: int | None = None,
        msg: object | None = None,
        delta: float | None = None,
    ) -> None:
        message = None if msg is None else str(msg)
        if delta is not None:
            self._assertions.assertAlmostEqual(first, second, msg=message, delta=delta)
        else:
            self._assertions.assertAlmostEqual(
                first,
                second,
                places=7 if places is None else places,
                msg=message,
            )

    def assertRegex(
        self,
        text: str,
        expected_regex: str,
        msg: str | None = None,
    ) -> None:
        self._assertions.assertRegex(text, expected_regex, msg=msg)

    def assertTrue(self, expression: object, msg: str | None = None) -> None:
        self._assertions.assertTrue(expression, msg=msg)

    def assertFalse(self, expression: object, msg: str | None = None) -> None:
        self._assertions.assertFalse(expression, msg=msg)

    def assertIsNone(self, value: object, msg: str | None = None) -> None:
        self._assertions.assertIsNone(value, msg=msg)

    def assertIsNotNone(self, value: object, msg: str | None = None) -> None:
        self._assertions.assertIsNotNone(value, msg=msg)

    def assertIn(
        self,
        member: object,
        container: Container[object],
        msg: str | None = None,
    ) -> None:
        self._assertions.assertIn(member, container, msg=msg)

    def assertNotIn(
        self,
        member: object,
        container: Container[object],
        msg: str | None = None,
    ) -> None:
        self._assertions.assertNotIn(member, container, msg=msg)

    def subTest(self, msg: str | None = None, **params: object) -> AbstractContextManager[object]:
        return self._assertions.subTest(msg=msg, **params)

    def fail(self, msg: str | None = None) -> NoReturn:
        self._assertions.fail(msg)

    def setUp(self) -> None:
        self.temporary = tempfile.TemporaryDirectory(prefix="mcp-semantic-parity-")
        self.base = Path(self.temporary.name).resolve()
        self.root, self.island, self.incoming = parity_workspace(self.base)

    async def cli_process(self, module: str, *arguments: str) -> subprocess.CompletedProcess[str]:
        if module == "kicad_tooling.design_lint":
            self._isolate_unrelated_native_pcb_inventory()
        return await parity_cli_process(self.base, self.root, module, *arguments)

    async def cli(
        self,
        module: str,
        model: type[McpParityModel],
        *arguments: str,
        expected_exit: int = 0,
    ) -> McpParityModel:
        process = await self.cli_process(module, *arguments)
        self.assertEqual(process.returncode, expected_exit, process.stderr + process.stdout)
        return parse_model_text(process.stdout, model)

    async def call(
        self,
        client: Client,
        tool: str,
        model: type[McpParityModel],
        arguments: Mapping[str, JsonValue] | None = None,
    ) -> McpParityModel:
        if tool == "inspect_design_lint":
            self._isolate_unrelated_native_pcb_inventory()
        result = await client.call_tool(tool, dict(arguments or {}))
        if result.is_error:
            self.fail(f"MCP tool {tool} failed: {result.content!r}")
        if result.structured_content is None:
            self.fail(f"MCP tool {tool} returned no structured result")
        return model.model_validate_json(json.dumps(result.structured_content))

    def _isolate_unrelated_native_pcb_inventory(self) -> None:
        contract_path = self.island / "tests/contract.json"
        contract = read_model(contract_path, ProjectTestContract)
        policy = parity_design_lint_policy(contract.design_lint or DesignLintPolicy())
        if contract.design_lint != policy:
            write_model(contract_path, contract.model_copy(update={"design_lint": policy}))

    @staticmethod
    def semantic(report: BaseModel, receipt: str | None = None) -> JsonValue:
        def normalize(value: JsonValue, field: str | None = None) -> JsonValue:
            if isinstance(value, dict):
                return {key: normalize(item, key) for key, item in value.items()}
            if isinstance(value, list):
                return [normalize(item) for item in value]
            if isinstance(value, str):
                if field == "started_utc":
                    return "<command-start>"
                if receipt is not None:
                    value = value.replace(receipt, "<receipt>")
                if field == "stderr":
                    value = re.sub(
                        r"(?m)^(Ran \d+ tests? in )\d+(?:\.\d+)?s$", r"\1<elapsed>s", value
                    )
            return value

        report_value = _report_json_object(report)
        return normalize_per_run_pcb_geometry_paths(normalize(report_value))

    def receipt_equal(
        self,
        cli: BaseModel,
        mcp: BaseModel,
        field: str = "run_directory",
    ) -> None:
        left = _report_json_object(cli).get(field)
        right = _report_json_object(mcp).get(field)
        if not isinstance(left, str) or not isinstance(right, str):
            self.fail(f"receipt field {field!r} must be a string path")
        self.assertNotEqual(left, right)
        self.assertTrue(Path(left).is_relative_to(self.root / "build"))
        self.assertTrue(Path(right).is_relative_to(self.root / "build"))
        self.assertEqual(self.semantic(cli, left), self.semantic(mcp, right))

    def import_args(self) -> JsonObject:
        return {
            "source": self.incoming.relative_to(self.root).as_posix(),
            "project_id": "incoming",
            "toolchain_id": "kicad-10.0.5",
        }

    def damage_import(self) -> None:
        self.incoming.with_suffix(".kicad_sch").write_text(
            '(kicad_sch (sheet (property "Sheetfile" "missing.kicad_sch")))',
            encoding="utf-8",
        )

    def native_evidence(self) -> Path:
        """Retain a valid netlist whose independent electrical check explicitly failed."""
        return parity_native_evidence(self.root, self.island)

    def rehash_native_netlist(self, native: Path) -> None:
        """Refresh the retained synthetic netlist digest after a test mutation."""
        netlist = native.parent / "netlist.xml"
        summary = read_model(native, ValidationSummary)
        write_model(
            native,
            summary.model_copy(
                update={
                    "artifacts_sha256": {
                        **summary.artifacts_sha256,
                        "netlist.xml": digest(netlist),
                    }
                }
            ),
        )


def semantic_design_lint_report(report: DesignLintReport) -> JsonObject:
    """Remove per-run PCB geometry output IDs before semantic parity comparison."""
    return normalize_per_run_pcb_geometry_paths(_report_json_object(report))


def _report_json_object(report: BaseModel) -> JsonObject:
    """Validate a Pydantic report dump at the test's JSON comparison boundary."""
    return TypeAdapter(JsonObject).validate_python(report.model_dump(mode="json"))


@overload
def normalize_per_run_pcb_geometry_paths(value: JsonObject) -> JsonObject: ...


@overload
def normalize_per_run_pcb_geometry_paths(value: JsonValue) -> JsonValue: ...


def normalize_per_run_pcb_geometry_paths(value: JsonValue) -> JsonValue:
    """Normalize run IDs while traversing a JSON value in test comparisons."""
    if isinstance(value, dict):
        return {key: normalize_per_run_pcb_geometry_paths(item) for key, item in value.items()}
    if isinstance(value, list):
        return [normalize_per_run_pcb_geometry_paths(item) for item in value]
    if isinstance(value, str):
        return normalize_per_run_pcb_geometry_snapshot_path(value)
    return value


def comprehensive_lint_netlist() -> str:
    """Read the synthetic XML used by the broad design-lint parity case."""
    path = Path(__file__).parent / "fixtures/design_lint/mcp-parity/comprehensive-netlist.xml"
    return path.read_text(encoding="utf-8")


def pcb_native_snapshot_shim() -> str:
    """Read the synthetic native snapshot executable used by PCB parity tests."""
    path = Path(__file__).parent / "fixtures/design_lint/mcp-parity/pcb-native-snapshot-shim.py"
    return path.read_text(encoding="utf-8")


def run_mcp_parity(case_type: type[McpParityHarness], method_name: str) -> None:
    """Run one legacy async parity body from an ordinary pytest function."""
    case = case_type()
    try:
        case.setUp()
        asyncio.run(getattr(case, method_name)())
    finally:
        temporary = case.temporary
        if temporary is not None:
            temporary.cleanup()
