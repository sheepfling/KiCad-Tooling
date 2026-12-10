"""Shared isolated roots for diagnostic-guidance tests."""

from __future__ import annotations

import tempfile
import unittest
from pathlib import Path


class DiagnosticFixture(unittest.TestCase):
    def setUp(self) -> None:
        temporary = tempfile.TemporaryDirectory(prefix="kicad-diagnostics-")
        self.addCleanup(temporary.cleanup)
        self.root = Path(temporary.name)
