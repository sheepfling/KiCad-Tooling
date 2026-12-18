"""The cohort operator CLI must remain represented in the surface catalog."""

import pytest

from kicad_tooling.hwrepo.surface import inspect_tool_surfaces
from tests.support import reference_root

pytestmark = [pytest.mark.design_lint, pytest.mark.parity_lint]


def test_cohort_cli_signature_matches_catalog() -> None:
    report = inspect_tool_surfaces(reference_root(), require_live_mcp=True)
    assert not [issue for issue in report.issues if issue.code == "cli_signature_drift"]
