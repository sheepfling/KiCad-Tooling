"""Verify native zone priority values and defaults."""

import json
import os
import subprocess
from pathlib import Path

import pytest

from tests.synthetic_design_lint_project import PINNED_NATIVE_KICAD_IMAGES

FIXTURES = Path(__file__).parent / "fixtures/design_lint/pcb-zone-priority"
pytestmark = [
    pytest.mark.design_lint,
    pytest.mark.pcb_lint,
    pytest.mark.native_kicad,
    pytest.mark.slow,
    pytest.mark.design_lint_rule(rule_id="pcb.zone_priority_mismatch"),
    pytest.mark.skipif(
        os.environ.get("KICAD_RUN_NATIVE_PCB_ZONE_PRIORITY") != "1",
        reason="Requires pinned KiCad containers",
    ),
]


@pytest.mark.parametrize("version", tuple(PINNED_NATIVE_KICAD_IMAGES))
@pytest.mark.parametrize(("name", "priority"), (("low", 1), ("expected", 2), ("default", 0)))
def test_native_zone_priority(version, name, priority):
    command = [
        "docker",
        "run",
        "--rm",
        "--platform",
        "linux/amd64",
        "--network",
        "none",
        "--read-only",
        "--tmpfs",
        "/tmp:rw,nosuid,nodev,size=64m",
        "-e",
        "HOME=/tmp",
        "-v",
        f"{FIXTURES.resolve()}:/probe:ro",
        "--entrypoint",
        "python3",
        PINNED_NATIVE_KICAD_IMAGES[version],
        "/probe/native_probe.py.in",
        f"/probe/{name}.kicad_pcb",
    ]
    result = subprocess.run(command, capture_output=True, text=True, timeout=120, check=True)
    assert json.loads(result.stdout.strip().splitlines()[-1]) == {
        "version": version,
        "priorities": [priority],
    }
