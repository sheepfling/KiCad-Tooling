"""Release CLI/MCP parity and archive replay using explicit synthetic applicability."""

from __future__ import annotations

import json
import shutil
import sys
import unittest
import zipfile
from contextlib import redirect_stdout
from io import StringIO
from unittest.mock import patch

import pytest

from kicad_tooling import release as cli
from kicad_tooling.hwrepo import mcp_workflow as workflow
from kicad_tooling.hwrepo.analysis_state_models import AnalysisNotApplicable
from kicad_tooling.hwrepo.contracts import read_model, write_model
from kicad_tooling.hwrepo.electrical_report_models import ElectricalAnalysisReport
from kicad_tooling.hwrepo.electrical_setup import initialize
from kicad_tooling.hwrepo.evidence import digest
from kicad_tooling.hwrepo.models import (
    CheckEvidence,
    ElectricalAnalysisContract,
    ReleaseManifest,
    ValidationSummary,
)
from kicad_tooling.hwrepo.project_configuration_sources import ProjectConfigurationSources
from kicad_tooling.hwrepo.release_package_models import ReleasePackageIndex
from kicad_tooling.hwrepo.source_state_models import (
    SourceStateCaptureComparison,
    SourceStateCaptureResult,
    SourceStateCaptureStatus,
)
from tests import test_mcp_workflow, test_release_evidence
from tests.json_types import JsonObject
from tests.support import captured_source_state


class ReleaseElectricalTests(unittest.TestCase):
    def setUp(self) -> None:
        fixture = test_release_evidence.ReleaseEvidenceTests()
        fixture.setUp()
        self.addCleanup(fixture.doCleanups)
        self.fixture = fixture
        self.root = fixture.root
        setup = initialize(self.root, fixture.project_id, "47")
        na = AnalysisNotApplicable(mode="not_applicable", reason="Synthetic archive test only")
        write_model(
            self.root / setup.contract,
            ElectricalAnalysisContract(
                project_id=fixture.project_id,
                ngspice_version="47",
                grounding=na,
                pcb_return_paths=na,
                power=na,
                high_frequency=na,
                test_access=na,
            ),
        )
        contract_path = self.root / f"examples/projects/{fixture.project_id}/tests/contract.json"
        contract = json.loads(contract_path.read_text())
        contract["validation"]["components"] = {"R1": {"value": "synthetic", "footprint": ""}}
        contract_path.write_text(json.dumps(contract))
        fixture.git("add", "--all")
        fixture.git(
            "-c",
            "user.name=Test fixture",
            "-c",
            "user.email=fixture@example.invalid",
            "commit",
            "-qm",
            "Synthetic electrical applicability",
        )
        self.source = captured_source_state(self.root)
        native = read_model(fixture.native_path, ValidationSummary)
        hashes = {name: self.source.files_sha256[name] for name in fixture.config.required_inputs}
        checks = dict(native.checks)
        checks.update(grounding=CheckEvidence(status="PASS"), netlist=CheckEvidence(status="PASS"))
        for name in ("source_scope", "source_unchanged"):
            checks[name] = checks[name].model_copy(update={"source_hashes": hashes})
        netlist = fixture.native_path.parent / "netlist.xml"
        netlist.write_text(
            '<export><components><comp ref="R1"><value>synthetic</value>'
            "</comp></components><nets/></export>"
        )
        shutil.copy2(
            fixture.native_path.parent / "version.command.json",
            fixture.native_path.parent / "netlist.command.json",
        )
        artifacts = dict(native.artifacts_sha256)
        artifacts.update(
            {
                name: digest(fixture.native_path.parent / name)
                for name in ("netlist.xml", "netlist.command.json")
            }
        )
        write_model(
            fixture.native_path,
            native.model_copy(
                update={
                    "source": self.source,
                    "checked_commit": self.source.commit,
                    "checks": checks,
                    "artifacts_sha256": artifacts,
                }
            ),
        )

    def copy_native(
        self,
        _root,
        _project,
        output,
        _cli,
        _dependencies,
        export_only=False,
        assembly_variant=None,
        project_configuration_sources: ProjectConfigurationSources | None = None,
    ):
        self.assertFalse(export_only)
        shutil.copytree(self.fixture.native_path.parent, output)
        if project_configuration_sources is None:
            raise AssertionError("native fixture requires captured project configuration")
        summary = read_model(output / "summary.json", ValidationSummary)
        checks = dict(summary.checks)
        checks["project_configuration_sources"] = CheckEvidence(
            status="PASS",
            files=tuple(project_configuration_sources.source_hashes),
            source_hashes=project_configuration_sources.source_hashes,
        )
        checks["repository_source_capture"] = CheckEvidence(status="PASS")
        write_model(
            output / "summary.json",
            summary.model_copy(
                update={
                    "schema_version": "2",
                    "project_id": project_configuration_sources.project.id,
                    "toolchains_catalog_source": (
                        project_configuration_sources.toolchains_catalog_source
                    ),
                    "project_configuration_identity": project_configuration_sources.identity,
                    "checks": checks,
                    "source_capture": SourceStateCaptureComparison.from_results(
                        SourceStateCaptureResult(
                            status=SourceStateCaptureStatus.CAPTURED,
                            source=summary.source,
                        ),
                        SourceStateCaptureResult(
                            status=SourceStateCaptureStatus.CAPTURED,
                            source=summary.source,
                        ),
                    ),
                }
            ),
        )

    def command(self, *args: str) -> tuple[int, JsonObject]:
        output = StringIO()
        with (
            patch.object(sys, "argv", ["release", "--root", str(self.root), *args]),
            redirect_stdout(output),
        ):
            code = cli.main()
        return code, json.loads(output.getvalue())

    @pytest.mark.parity_lint
    def test_release_electrical_cli_mcp_roundtrip_and_missing_evidence(self) -> None:
        with (
            patch(
                "kicad_tooling.hwrepo.release_preparation.run_native", side_effect=self.copy_native
            ),
            patch(
                "kicad_tooling.hwrepo.mcp_release_workflow.doctor",
                return_value=test_mcp_workflow.runner_report(),
            ),
            patch(
                "kicad_tooling.hwrepo.mcp_release_workflow.cli_executable", return_value="kicad-cli"
            ),
        ):
            code, prepared = self.command(
                "prepare",
                "--project",
                self.fixture.project_id,
                "--release-id",
                "cli-review",
                "--cli",
                "kicad-cli",
                "--json",
            )
            self.assertEqual(code, 0)
            mcp = workflow.prepare_review(self.root, self.fixture.project_id, "mcp-review", "local")
        self.assertEqual(set(prepared["evidence"]["electrical"]), {self.fixture.project_id})
        self.assertEqual(set(mcp.evidence.electrical), {self.fixture.project_id})
        self.assertIsNone(mcp.approval)
        for release_id in ("cli-review", "mcp-review"):
            name = f"build/releases/{release_id}/manifest.json"
            manifest = read_model(self.root / name, ReleaseManifest)
            evidence = manifest.evidence
            self.assertIsNotNone(evidence)
            native_summary = read_model(
                self.root / evidence.native[self.fixture.project_id].path,
                ValidationSummary,
            )
            electrical_report = read_model(
                self.root / evidence.electrical[self.fixture.project_id].path,
                ElectricalAnalysisReport,
            )
            self.assertEqual(native_summary.schema_version, "2")
            self.assertEqual(electrical_report.schema_version, "2")
            self.assertEqual(
                native_summary.project_configuration_identity,
                electrical_report.project_configuration_identity,
            )
            code, checked = self.command("check", "--manifest", name)
            self.assertEqual(code, 0, checked)
            self.assertEqual(
                checked, workflow.check_release(self.root, name).model_dump(mode="json")
            )
            packaged = workflow.package_release(self.root, name, release_id)
            self.assertEqual(packaged.status, "PASS")
            self.assertTrue(packaged.source_stable)
            self.assertTrue(packaged.artifact_enumeration_complete)
            self.assertTrue(packaged.evidence_references_match)
            self.assertTrue(packaged.report_artifact_digests_match)
            archive = f"build/packages/{release_id}.zip"
            with zipfile.ZipFile(self.root / archive) as package_archive:
                package_index = ReleasePackageIndex.model_validate_json(
                    package_archive.read("package.json")
                )
            self.assertEqual(package_index.schema_version, "3")
            self.assertTrue(package_index.source_stable)
            self.assertTrue(package_index.artifact_enumeration_complete)
            self.assertTrue(package_index.evidence_references_match)
            self.assertTrue(package_index.report_artifact_digests_match)
            self.assertIn(
                self.fixture.project_id,
                {item.project_id for item in package_index.project_configuration_identities},
            )
            selected_identity = next(
                identity
                for identity in package_index.project_configuration_identities
                if identity.project_id == self.fixture.project_id
            )
            self.assertEqual(native_summary.project_configuration_identity, selected_identity)
            self.assertEqual(electrical_report.project_configuration_identity, selected_identity)
            self.assertEqual(self.command("verify", "--archive", str(self.root / archive))[0], 0)
            restored = workflow.restore_package(self.root, archive, release_id)
            self.assertEqual(restored.status, "PASS")
            self.assertEqual(
                captured_source_state(self.root / "build/restores" / release_id), self.source
            )
            if release_id == "cli-review":
                tampered_archive = self.root / "build/packages/cli-review-tampered.zip"
                tampered_identities = tuple(
                    identity.model_copy(
                        update={
                            "project_manifest": identity.project_manifest.model_copy(
                                update={"sha256": "f" * 64}
                            )
                        }
                    )
                    for identity in package_index.project_configuration_identities
                )
                tampered_index = package_index.model_copy(
                    update={"project_configuration_identities": tampered_identities}
                )
                with (
                    zipfile.ZipFile(self.root / archive) as original,
                    zipfile.ZipFile(tampered_archive, "w") as tampered,
                ):
                    for member in original.infolist():
                        data = (
                            tampered_index.model_dump_json().encode("utf-8")
                            if member.filename == "package.json"
                            else original.read(member.filename)
                        )
                        tampered.writestr(member, data)
                with self.assertRaisesRegex(ValueError, "configuration identities differ"):
                    workflow.restore_package(
                        self.root,
                        "build/packages/cli-review-tampered.zip",
                        "cli-review-tampered",
                    )
                self.assertFalse((self.root / "build/restores/cli-review-tampered").exists())

                legacy_archive = self.root / "build/packages/cli-review-legacy.zip"
                with (
                    zipfile.ZipFile(self.root / archive) as current,
                    zipfile.ZipFile(legacy_archive, "w") as legacy,
                ):
                    for member in current.infolist():
                        if member.filename == "package.json":
                            legacy_index = json.loads(current.read(member.filename))
                            legacy_index["schema_version"] = "1"
                            legacy_index.pop("project_configuration_identities", None)
                            data = json.dumps(legacy_index).encode("utf-8")
                        else:
                            data = current.read(member.filename)
                        legacy.writestr(member, data)
                legacy_restored = workflow.restore_package(
                    self.root,
                    "build/packages/cli-review-legacy.zip",
                    "cli-review-legacy",
                )
                self.assertEqual(legacy_restored.status, "PASS")
                self.assertEqual(
                    captured_source_state(self.root / "build/restores/cli-review-legacy"),
                    self.source,
                )
            review = (self.root / f"build/releases/{release_id}/review.md").read_text()
            self.assertIn("PASS", review)
            bad = manifest.model_copy(
                update={"evidence": manifest.evidence.model_copy(update={"electrical": {}})}
            )
            write_model(self.root / name, bad)
            code, failed = self.command("check", "--manifest", name)
            self.assertEqual(code, 1)
            self.assertEqual(
                failed, workflow.check_release(self.root, name).model_dump(mode="json")
            )
            self.assertIn("RELEASE_EVIDENCE", {row["code"] for row in failed["issues"]})
            with self.assertRaises(ValueError):
                workflow.package_release(self.root, name, release_id + "-missing")
