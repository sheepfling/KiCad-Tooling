"""Compare rectangular paste dimensions with pinned native KiCad."""

import json
import os
import subprocess
from pathlib import Path

import pytest

from tests.synthetic_design_lint_project import PINNED_NATIVE_KICAD_IMAGES

FIXTURES = Path(__file__).parent / "fixtures/design_lint/pcb-paste-aperture"
pytestmark = [
    pytest.mark.design_lint,
    pytest.mark.pcb_lint,
    pytest.mark.native_kicad,
    pytest.mark.slow,
    pytest.mark.design_lint_rule(rule_id="pcb.paste_aperture_outside_range"),
    pytest.mark.skipif(
        os.environ.get("KICAD_RUN_NATIVE_PCB_PASTE_APERTURE_FIXTURES") != "1",
        reason="Runs in pinned KiCad containers",
    ),
]


@pytest.mark.parametrize("version", tuple(PINNED_NATIVE_KICAD_IMAGES))
@pytest.mark.parametrize(
    ("name", "first", "second"),
    [
        ("boundary", [880000, 1780000], [880000, 1780000]),
        ("fault", [700000, 1600000], [700000, 1600000]),
        ("override", [900000, 1800000], [880000, 1780000]),
    ],
)
def test_native_paste_aperture(
    version: str, name: str, first: list[int], second: list[int]
) -> None:
    command = (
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
    )
    result = subprocess.run(command, capture_output=True, text=True, timeout=120, check=True)
    assert json.loads(result.stdout.strip().splitlines()[-1]) == {
        "version": version,
        "apertures": {"J1.1": first, "J2.1": second},
    }
