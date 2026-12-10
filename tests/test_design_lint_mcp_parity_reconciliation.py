"""The CLI and MCP reconcile the same saved source-bound lint report."""

from __future__ import annotations

import asyncio
import json
import os
import subprocess
import sys
from pathlib import Path

import pytest
from mcp import Client

pytestmark = [
    pytest.mark.design_lint,
    pytest.mark.evidence_lint,
    pytest.mark.parity_lint,
    pytest.mark.slow,
]

from kicad_tooling.hwrepo.contracts import read_model, write_model
from kicad_tooling.hwrepo.design_lint_finding_models import (
    DesignLintIgnore,
    DesignLintRuleOverride,
)
from kicad_tooling.hwrepo.design_lint_reconciliation import design_lint_report_sha256
from kicad_tooling.hwrepo.design_lint_reconciliation_models import (
    DesignLintReconciliationReport,
)
from kicad_tooling.hwrepo.design_lint_reconciliation_readback_models import (
    DesignLintReconciliationReadback,
)
from kicad_tooling.hwrepo.design_lint_reconciliation_text import reconciliation_text
from kicad_tooling.hwrepo.design_lint_report_models import DesignLintReport
from kicad_tooling.hwrepo.design_lint_report_status_models import (
    ReportStatusBasis,
    ReportStatusCause,
)
from kicad_tooling.hwrepo.evidence import digest
from kicad_tooling.hwrepo.mcp_server import create_server
from kicad_tooling.hwrepo.models import (
    ConnectorInterfaceReview,
    ConnectorInventoryReview,
    DesignLintPolicy,
    ProjectManifest,
    ProjectTestContract,
    ValidationSummary,
)
from tests.design_lint_mcp_parity_report_support import DesignLintMcpParityReportHarness
from tests.mcp_parity_support import parity_design_lint_policy, run_mcp_parity
from tests.synthetic_design_lint_project import run_design_lint_cli, synthetic_design_lint_project

_NETLIST_FIXTURE = (
    Path(__file__).resolve().parent / "fixtures/design_lint/connectivity-snapshot/netlist.xml"
)


def _refresh_netlist_artifact(root: Path, summary_path: Path, content: str) -> None:
    netlist_path = root / "build/native/controller/netlist.xml"
    netlist_path.write_text(content, encoding="utf-8")
    summary = read_model(summary_path, ValidationSummary)
    artifact_hashes = dict(summary.artifacts_sha256)
    artifact_hashes["netlist.xml"] = digest(netlist_path)
    write_model(summary_path, summary.model_copy(update={"artifacts_sha256": artifact_hashes}))


@pytest.mark.parametrize(
    ("metadata_change", "blocked_baseline"),
    ((True, False), (False, False), (False, True)),
    ids=("pin-metadata", "digest-only", "blocked-baseline"),
)
def test_design_lint_reconciliation_cli_mcp_parity(
    tmp_path: Path, metadata_change: bool, blocked_baseline: bool
) -> None:
    root, native = synthetic_design_lint_project(
        tmp_path,
        parity_design_lint_policy(DesignLintPolicy()),
    )
    baseline_netlist = _NETLIST_FIXTURE.read_text(encoding="utf-8")
    _refresh_netlist_artifact(root, native, baseline_netlist)

    baseline_process = run_design_lint_cli(tmp_path, root, native)
    assert baseline_process.returncode in (0, 1), baseline_process.stderr
    baseline = DesignLintReport.model_validate_json(baseline_process.stdout)
    if blocked_baseline:
        baseline_issue = "Synthetic baseline finding inventory is incomplete"
        baseline = DesignLintReport.model_validate(
            {
                **baseline.model_dump(mode="python"),
                "status": "BLOCKED",
                "issues": (baseline_issue,),
                "status_basis": ReportStatusBasis(
                    causes=(
                        ReportStatusCause(
                            code="finding_disposition_blocked",
                            issue_indexes=(0,),
                        ),
                    )
                ).model_dump(mode="python"),
            }
        )
        assert baseline.status == "BLOCKED"
        assert baseline.issues == (baseline_issue,)
    assert baseline.connectivity_snapshot is not None
    assert baseline.connectivity_snapshot.pin_metadata_coverage == "COMPLETE"
    baseline_path = root / "lint-baseline.json"
    baseline_path.write_text(baseline.model_dump_json(), encoding="utf-8")

    changed_netlist = (
        baseline_netlist.replace(
            '<pin num="4" name="GND" type="passive" />',
            '<pin num="4" name="RETURN" type="passive" />',
            1,
        )
        if metadata_change
        else baseline_netlist + "\n"
    )
    assert changed_netlist != baseline_netlist
    _refresh_netlist_artifact(root, native, changed_netlist)
    cli_process = subprocess.run(
        (
            sys.executable,
            "-I",
            "-B",
            "-m",
            "kicad_tooling.design_lint",
            "--root",
            str(root),
            "--project",
            "controller",
            "--native-summary",
            str(native),
            "--baseline-report",
            baseline_path.name,
            "--format",
            "json",
        ),
        cwd=tmp_path,
        text=True,
        capture_output=True,
        check=False,
        timeout=60,
    )
    cli = DesignLintReconciliationReport.model_validate_json(cli_process.stdout)
    assert cli_process.returncode == 1

    async def reconcile_with_mcp() -> DesignLintReconciliationReport:
        async with Client(create_server(root), mode="legacy") as client:
            result = await client.call_tool(
                "reconcile_design_lint",
                {
                    "project_id": "controller",
                    "native_summary": native.relative_to(root).as_posix(),
                    "baseline_report_json": baseline.model_dump_json(),
                },
            )
        assert not result.is_error, result.content
        assert result.structured_content is not None
        return DesignLintReconciliationReport.model_validate_json(
            json.dumps(result.structured_content)
        )

    mcp = asyncio.run(reconcile_with_mcp())
    assert cli == mcp
    if blocked_baseline:
        assert cli.status == "BLOCKED"
        assert cli.transitions == ()
        assert sorted(item.fingerprint for item in cli.baseline_findings) == sorted(
            item.fingerprint for item in baseline.findings
        )
        assert cli.baseline_issues == baseline.issues
        assert cli.baseline_status == "BLOCKED"
        assert cli.issue is not None and "Baseline design-lint report is BLOCKED" in cli.issue
        rendered = reconciliation_text(cli)
        assert "Design-lint reconciliation: BLOCKED" in rendered
        assert baseline.issues[0] in rendered
        assert "NO_LONGER_REPORTED" not in rendered
        text_process = subprocess.run(
            (
                sys.executable,
                "-I",
                "-B",
                "-m",
                "kicad_tooling.design_lint",
                "--root",
                str(root),
                "--project",
                "controller",
                "--native-summary",
                str(native),
                "--baseline-report",
                baseline_path.name,
                "--format",
                "text",
            ),
            cwd=tmp_path,
            text=True,
            capture_output=True,
            check=False,
            timeout=60,
        )
        assert text_process.returncode == 1
        assert "Design-lint reconciliation: BLOCKED" in text_process.stdout
        assert baseline.issues[0] in text_process.stdout
        assert "NO_LONGER_REPORTED" not in text_process.stdout
        return
    assert cli.status == "REVIEW", cli.model_dump_json(indent=2)
    assert cli.pin_metadata_comparison == "COMPLETE"
    assert cli.connectivity_comparison == "COMPLETE"
    assert cli.connectivity_changes == ()
    assert tuple((item.pin, item.fields_changed) for item in cli.pin_metadata_changes) == (
        (("J1.4", ("function",)),) if metadata_change else ()
    )
    assert "Native netlist digest changed" in cli.context_changes


class _DesignLintPolicyReconciliationCases(DesignLintMcpParityReportHarness):
    async def _case_authored_mode_and_exact_ignore_survive_saved_reconciliation(self) -> None:
        native, _ = self.install_comprehensive_lint_report()
        manifest_path = self.island / "project.json"
        manifest = read_model(manifest_path, ProjectManifest)
        write_model(
            manifest_path,
            manifest.model_copy(
                update={
                    "connector_reviews": tuple(
                        ConnectorInterfaceReview(
                            reference=reference,
                            disposition="not_applicable",
                            basis="Synthetic policy-transition fixture isolates the lint route",
                        )
                        for reference in (*tuple(f"J{number}" for number in range(1, 13)), "U7")
                    ),
                    "connector_inventory_review": ConnectorInventoryReview(
                        basis="Synthetic policy-transition fixture reviewed connector candidates"
                    ),
                }
            ),
        )

        async with Client(create_server(self.root), mode="legacy") as client:
            baseline = await self.compare_lint_report(client, native, "REVIEW", 1)
            candidate = next(
                (
                    finding
                    for finding in baseline.findings
                    if finding.rule_id == "connector.unconnected_power_input"
                    and finding.subject == "J12.1: generic native power-input pin is unassigned"
                ),
                None,
            )
            if candidate is None:
                self.fail("comprehensive report is missing the policy-transition candidate")

            contract_path = self.island / "tests/contract.json"
            contract = read_model(contract_path, ProjectTestContract)
            policy = contract.design_lint
            if policy is None:
                self.fail("synthetic project is missing its authored design-lint policy")
            exact_ignore_reason = "Reviewed against the synthetic connector interface record"
            mode_reason = "Project review escalates this rule while retaining the exact exception"
            override = DesignLintRuleOverride(
                rule_id=candidate.rule_id,
                mode="block",
                reason=mode_reason,
            )
            ignore = DesignLintIgnore(
                rule_id=candidate.rule_id,
                fingerprint=candidate.fingerprint,
                reason=exact_ignore_reason,
            )
            self.assertFalse(any(item.rule_id == override.rule_id for item in policy.rules))
            write_model(
                contract_path,
                contract.model_copy(
                    update={
                        "design_lint": policy.model_copy(
                            update={
                                "rules": (*policy.rules, override),
                                "ignores": (*policy.ignores, ignore),
                            }
                        )
                    }
                ),
            )

            current = await self.compare_lint_report(client, native, "REVIEW", 1)
            ignored = next(
                finding
                for finding in current.findings
                if finding.fingerprint == candidate.fingerprint
            )
            self.assertEqual(ignored.rule_id, candidate.rule_id)
            self.assertEqual(ignored.mode, "block")
            self.assertEqual(ignored.disposition, "IGNORED")
            self.assertEqual(ignored.reason, exact_ignore_reason)
            self.assertEqual(current.rule_overrides[-1], override)
            self.assertEqual(current.policy_path, baseline.policy_path)
            self.assertNotEqual(current.policy_sha256, baseline.policy_sha256)
            self.assertEqual(current.project_manifest_sha256, baseline.project_manifest_sha256)
            self.assertEqual(current.source_hashes, baseline.source_hashes)
            self.assertEqual(current.native_status, "FAIL")
            self.assertFalse(current.build_authorized)

            baseline_relative = Path("build/design-lint-policy-baseline.json")
            baseline_path = self.root / baseline_relative
            baseline_path.parent.mkdir(parents=True, exist_ok=True)
            baseline_path.write_text(baseline.model_dump_json(), encoding="utf-8")
            cli = await self.cli(
                "kicad_tooling.design_lint",
                DesignLintReconciliationReport,
                "--project",
                "controller",
                "--native-summary",
                native.relative_to(self.root).as_posix(),
                "--baseline-report",
                baseline_relative.as_posix(),
                expected_exit=1,
            )
            mcp = await self.call(
                client,
                "reconcile_design_lint",
                DesignLintReconciliationReport,
                {
                    "project_id": "controller",
                    "native_summary": native.relative_to(self.root).as_posix(),
                    "baseline_report_json": baseline.model_dump_json(),
                },
            )

        self.assertEqual(cli, mcp)
        self.assertEqual(cli.status, "REVIEW")
        self.assertFalse(cli.build_authorized)
        self.assertEqual(cli.baseline_policy_path, baseline.policy_path)
        self.assertEqual(cli.current_policy_path, current.policy_path)
        self.assertEqual(cli.baseline_policy_sha256, baseline.policy_sha256)
        self.assertEqual(cli.current_policy_sha256, current.policy_sha256)
        self.assertIn("Project lint-policy digest changed", cli.context_changes)
        self.assertIn("Project rule overrides changed", cli.context_changes)
        transition = next(
            item for item in cli.transitions if item.fingerprint == candidate.fingerprint
        )
        self.assertEqual(transition.kind, "RECLASSIFIED")
        self.assertEqual(transition.baseline, candidate)
        self.assertIsNotNone(transition.current)
        self.assertEqual(transition.current.mode, "block")
        self.assertEqual(transition.current.disposition, "IGNORED")
        self.assertEqual(transition.current.reason, exact_ignore_reason)
        self.assertEqual(
            {item.rule_id: item for item in cli.baseline_rule_overrides},
            {item.rule_id: item for item in baseline.rule_overrides},
        )
        self.assertEqual(
            {item.rule_id: item for item in cli.current_rule_overrides},
            {item.rule_id: item for item in current.rule_overrides},
        )
        self.assertIn(exact_ignore_reason, reconciliation_text(cli))

        text_process = await asyncio.to_thread(
            subprocess.run,
            (
                sys.executable,
                "-I",
                "-B",
                "-m",
                "kicad_tooling.design_lint",
                "--root",
                str(self.root),
                "--project",
                "controller",
                "--native-summary",
                native.relative_to(self.root).as_posix(),
                "--baseline-report",
                baseline_relative.as_posix(),
                "--format",
                "text",
            ),
            cwd=self.base,
            env=os.environ.copy(),
            text=True,
            capture_output=True,
            check=False,
            timeout=60,
        )
        self.assertEqual(text_process.returncode, 1, text_process.stderr)
        self.assertIn("Design-lint reconciliation: REVIEW", text_process.stdout)
        self.assertIn("RECLASSIFIED", text_process.stdout)
        self.assertIn(exact_ignore_reason, text_process.stdout)
        self.assertIn("Project lint-policy digest changed", text_process.stdout)


def test_design_lint_policy_transition_reconciliation_cli_mcp_parity() -> None:
    run_mcp_parity(
        _DesignLintPolicyReconciliationCases,
        "_case_authored_mode_and_exact_ignore_survive_saved_reconciliation",
    )


def test_design_lint_reconciliation_readback_cli_mcp_parity(tmp_path: Path) -> None:
    root, native = synthetic_design_lint_project(
        tmp_path,
        parity_design_lint_policy(DesignLintPolicy()),
    )
    baseline_process = run_design_lint_cli(tmp_path, root, native)
    assert baseline_process.returncode in (0, 1), baseline_process.stderr
    baseline = DesignLintReport.model_validate_json(baseline_process.stdout)
    baseline_relative = Path("build/design-lint-readback-baseline.json")
    baseline_path = root / baseline_relative
    baseline_path.parent.mkdir(parents=True, exist_ok=True)
    baseline_path.write_text(baseline.model_dump_json(), encoding="utf-8")

    cli_process = subprocess.run(
        (
            sys.executable,
            "-I",
            "-B",
            "-m",
            "kicad_tooling.design_lint",
            "--root",
            str(root),
            "--project",
            "controller",
            "--native-summary",
            native.relative_to(root).as_posix(),
            "--baseline-report",
            baseline_relative.as_posix(),
            "--include-current-report",
            "--format",
            "json",
        ),
        cwd=tmp_path,
        text=True,
        capture_output=True,
        check=False,
        timeout=60,
    )
    assert cli_process.returncode in (0, 1), cli_process.stderr
    cli = DesignLintReconciliationReadback.model_validate_json(cli_process.stdout)

    async def reconcile_with_mcp() -> DesignLintReconciliationReadback:
        async with Client(create_server(root), mode="legacy") as client:
            result = await client.call_tool(
                "reconcile_design_lint_with_current_report",
                {
                    "project_id": "controller",
                    "native_summary": native.relative_to(root).as_posix(),
                    "baseline_report_json": baseline.model_dump_json(),
                },
            )
        assert not result.is_error, result.content
        assert result.structured_content is not None
        return DesignLintReconciliationReadback.model_validate_json(
            json.dumps(result.structured_content)
        )

    mcp = asyncio.run(reconcile_with_mcp())
    assert cli == mcp
    assert cli.reconciliation.current_report_sha256 == design_lint_report_sha256(cli.current_report)
    assert cli.current_report.project_id == cli.reconciliation.current_project_id
