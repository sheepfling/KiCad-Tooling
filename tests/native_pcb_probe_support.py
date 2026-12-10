"""Shared loader for deterministic tests of assembled native PCB probe helpers."""

from __future__ import annotations

import runpy
from pathlib import Path
from tempfile import TemporaryDirectory
from types import ModuleType
from unittest.mock import patch

from kicad_tooling.hwrepo.pcb_return_path_capture import native_probe_source


def native_probe_helpers(
    pcbnew_module: ModuleType | None = None,
) -> ModuleType:
    """Load the probe source into a module namespace with an optional fake pcbnew."""
    module = ModuleType("pcbnew") if pcbnew_module is None else pcbnew_module
    with TemporaryDirectory() as temporary_directory:
        probe_path = Path(temporary_directory) / "native_pcb_probe.py"
        probe_path.write_text(native_probe_source(), encoding="utf-8")
        with patch.dict("sys.modules", {"pcbnew": module}):
            namespace = runpy.run_path(str(probe_path), run_name="native_pcb_probe_test")
    helpers = ModuleType("native_pcb_probe_test")
    helpers.__dict__.update(namespace)
    helpers.__dict__["via_copper_edge_clearance_nm"] = namespace["_via_copper_edge_clearance_nm"]
    return helpers
