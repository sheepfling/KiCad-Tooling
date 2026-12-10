"""Keep CLI and MCP preparation errors on the same source-bound receipt route."""

from __future__ import annotations

import sys
import unittest
from contextlib import redirect_stderr
from io import StringIO
from unittest.mock import patch

import pytest
from mcp import Client

from kicad_tooling import release as release_cli
from kicad_tooling.hwrepo.contracts import read_model
from kicad_tooling.hwrepo.mcp_server import create_server
from kicad_tooling.hwrepo.models import EnvironmentCheck, ReleaseClass, TemplateDoctorReport
from kicad_tooling.hwrepo.release_operation_models import ReleasePreparationFailureReceipt
from tests import test_release_evidence
from tests.support import captured_source_state

pytestmark = pytest.mark.parity_lint


class ReleasePreparationFailureParityTests(unittest.IsolatedAsyncioTestCase):
    def setUp(self) -> None:
        self.fixture = test_release_evidence.ReleaseEvidenceTests()
        self.fixture.setUp()
        self.addCleanup(self.fixture.doCleanups)

    async def test_cli_and_mcp_retain_same_failed_candidate_disposition(self) -> None:
        runner_report = TemplateDoctorReport(
            native_requested=True,
            status="PASS",
            checks=(
                EnvironmentCheck(
                    id="native-runner",
                    required=True,
                    status="PASS",
                    expected="Synthetic runner",
                    observed="local",
                    next_action="Synthetic test evidence only",
                ),
            ),
        )

        def fail_portable_pipeline(*_args, **_kwargs):
            raise ValueError("Synthetic portable failure after output creation")

        with (
            patch(
                "kicad_tooling.hwrepo.release_preparation.run_project_static_pipeline",
                side_effect=fail_portable_pipeline,
            ),
            patch.object(
                sys,
                "argv",
                [
                    "kicad_tooling.release",
                    "prepare",
                    "--root",
                    str(self.fixture.root),
                    "--release-id",
                    "cli-failed",
                    "--project",
                    self.fixture.project_id,
                    "--cli",
                    "kicad-cli",
                ],
            ),
            redirect_stderr(StringIO()) as cli_error,
            self.assertRaises(SystemExit) as cli_exit,
        ):
            release_cli.main()
        self.assertEqual(cli_exit.exception.code, 2)
        self.assertIn("build/releases/cli-failed/preparation-failure.json", cli_error.getvalue())

        with (
            patch(
                "kicad_tooling.hwrepo.release_preparation.run_project_static_pipeline",
                side_effect=fail_portable_pipeline,
            ),
            patch("kicad_tooling.hwrepo.mcp_release_workflow.doctor", return_value=runner_report),
            patch(
                "kicad_tooling.hwrepo.mcp_release_workflow.cli_executable", return_value="kicad-cli"
            ),
        ):
            async with Client(
                create_server(
                    self.fixture.root,
                    allow_checks=True,
                    allow_exports=True,
                ),
                mode="legacy",
            ) as client:
                mcp_result = await client.call_tool(
                    "prepare_review_scope",
                    {
                        "release_id": "mcp-failed",
                        "project_ids": [self.fixture.project_id],
                        "runner": "local",
                    },
                )

        self.assertTrue(mcp_result.is_error)
        mcp_error = "\n".join(block.text for block in mcp_result.content if block.type == "text")
        self.assertIn("build/releases/mcp-failed/preparation-failure.json", mcp_error)
        self.assertIsNone(mcp_result.structured_content)

        for release_id in ("cli-failed", "mcp-failed"):
            output = self.fixture.root / "build/releases" / release_id
            receipt = read_model(
                output / "preparation-failure.json", ReleasePreparationFailureReceipt
            )
            request = receipt.request
            selected_project_ids = receipt.selected_project_ids
            assert request is not None
            assert selected_project_ids is not None
            self.assertEqual(receipt.source, captured_source_state(self.fixture.root))
            self.assertEqual(receipt.release_id, release_id)
            self.assertEqual(request.release_id, release_id)
            self.assertEqual(request.project_ids, (self.fixture.project_id,))
            self.assertEqual(request.variants, ())
            self.assertEqual(request.release_class, ReleaseClass.ENGINEERING_REVIEW)
            self.assertEqual(selected_project_ids, (self.fixture.project_id,))
            if release_id == "mcp-failed":
                self.assertEqual(
                    request.expected_source_commit,
                    receipt.source.commit,
                )
            else:
                self.assertIsNone(request.expected_source_commit)
            self.assertEqual(receipt.output, f"build/releases/{release_id}")
            self.assertEqual(
                receipt.failure,
                "ValueError: Synthetic portable failure after output creation",
            )
            self.assertEqual(receipt.retained_outputs, ())
            self.assertTrue(receipt.retained_output_inventory_complete)
            self.assertTrue(receipt.retained_output_inventory_stable)
            self.assertFalse((output / "manifest.json").exists())
