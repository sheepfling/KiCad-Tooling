"""Synthetic view-selection failures for the 3D visualization command."""

from __future__ import annotations

from pathlib import Path
from unittest.mock import patch

import pytest

from kicad_tooling.hwrepo.three_d import generate
from tests.visualize_test_support import PROJECT, VisualizeTestSupport

pytestmark = pytest.mark.template_checkout


class VisualizeViewSelectionTests(VisualizeTestSupport):
    def test_duplicate_views_are_rejected_before_native_runner_selection(self) -> None:
        with patch("kicad_tooling.hwrepo.three_d.doctor") as native:
            report = generate(
                self.root, PROJECT, views=("top", "top"), output=Path("build/duplicate-views")
            )
        self.assertEqual(report.status, "FAIL")
        self.assertIn("must be unique", report.error or "")
        native.assert_not_called()
