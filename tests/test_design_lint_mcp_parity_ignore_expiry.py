"""Project-owned ignore expiry survives CLI and MCP report serialization."""

import pytest
from mcp import Client

from kicad_tooling.hwrepo.contracts import read_model, write_model
from kicad_tooling.hwrepo.mcp_server import create_server
from kicad_tooling.hwrepo.models import DesignLintIgnore, ProjectTestContract
from tests.design_lint_mcp_parity_report_support import DesignLintMcpParityReportHarness
from tests.mcp_parity_support import run_mcp_parity

pytestmark = [
    pytest.mark.design_lint,
    pytest.mark.catalog_lint,
    pytest.mark.parity_lint,
    pytest.mark.slow,
    pytest.mark.template_checkout,
]


class _IgnoreExpiryParity(DesignLintMcpParityReportHarness):
    async def _case_expiry(self) -> None:
        native, _ = self.install_comprehensive_lint_report()
        async with Client(create_server(self.root), mode="legacy") as client:
            initial = await self.compare_lint_report(client, native, "REVIEW", 1)  # pyright: ignore[reportUnknownMemberType]
            finding = next(item for item in initial.findings if item.disposition == "OPEN")
            path = self.island / "tests/contract.json"
            contract = read_model(path, ProjectTestContract)
            policy = contract.design_lint
            assert policy is not None
            ignore = DesignLintIgnore(
                rule_id=finding.rule_id,
                fingerprint=finding.fingerprint,
                reason="Synthetic review",
                valid_through="2026-12-18",
            )
            for day, expired in (("2026-12-18", False), ("2026-12-19", True)):
                write_model(
                    path,
                    contract.model_copy(
                        update={
                            "design_lint": policy.model_copy(
                                update={"review_date": day, "ignores": (ignore,)}
                            )
                        }
                    ),
                )
                report = await self.compare_lint_report(client, native, "REVIEW", 1)  # pyright: ignore[reportUnknownMemberType]
                actual = next(
                    item for item in report.findings if item.fingerprint == finding.fingerprint
                )
                self.assertEqual(actual.disposition, "OPEN" if expired else "IGNORED")
                self.assertEqual(report.expired_ignores, (ignore,) if expired else ())
                self.assertEqual(report.review_date, day)


def test_ignore_expiry_cli_mcp_parity() -> None:
    run_mcp_parity(_IgnoreExpiryParity, "_case_expiry")
