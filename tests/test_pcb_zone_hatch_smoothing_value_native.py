"""Check the saved hatch smoothing value with pinned native KiCad readers."""

import json
import os
import subprocess
from pathlib import Path

import pytest

from tests.synthetic_design_lint_project import PINNED_NATIVE_KICAD_IMAGES

FIXTURES = Path(__file__).parent / "fixtures/design_lint/pcb-zone-hatch-smoothing-value"
pytestmark = [
    pytest.mark.design_lint,
    pytest.mark.pcb_lint,
    pytest.mark.native_kicad,
    pytest.mark.slow,
    pytest.mark.design_lint_rule(rule_id="pcb.zone_hatch_smoothing_value_mismatch"),
    pytest.mark.skipif(
        os.environ.get("KICAD_RUN_NATIVE_PCB_ZONE_HATCH_SMOOTHING_VALUE") != "1",
        reason="Requires pinned KiCad containers",
    ),
]


@pytest.mark.parametrize("version", tuple(PINNED_NATIVE_KICAD_IMAGES))
@pytest.mark.parametrize(("name", "level"), (("narrow", 250_000), ("boundary", 750_000)))
def test_native_zone_hatch_smoothing_value(version, name, level):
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
    payload = json.loads(result.stdout.strip().splitlines()[-1])
    assert payload == {
        "version": version,
        "zones": {"12345678-1234-5678-1234-567812345678": level},
    }
