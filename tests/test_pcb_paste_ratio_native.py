"""Confirm native paste ratio inheritance on pinned KiCad versions."""

import json
import os
import subprocess
from pathlib import Path

import pytest

from tests.synthetic_design_lint_project import PINNED_NATIVE_KICAD_IMAGES

FIXTURES = Path(__file__).parent / "fixtures/design_lint/pcb-paste-ratio"
pytestmark = [
    pytest.mark.design_lint,
    pytest.mark.pcb_lint,
    pytest.mark.native_kicad,
    pytest.mark.slow,
    pytest.mark.design_lint_rule(rule_id="pcb.paste_ratio_outside_range"),
    pytest.mark.skipif(
        os.environ.get("KICAD_RUN_NATIVE_PCB_PASTE_RATIO_FIXTURES") != "1",
        reason="Runs in pinned KiCad containers",
    ),
]


@pytest.mark.parametrize("version", tuple(PINNED_NATIVE_KICAD_IMAGES))
@pytest.mark.parametrize(
    ("name", "ratio", "first", "second"),
    [
        ("boundary", -50000, [-50000, -50000], [-50000, -50000]),
        ("absent", 0, [0, 0], [0, 0]),
        ("overrides", -50000, [0, 0], [-150000, -150000]),
        ("inherited", -50000, [0, 0], [-50000, -50000]),
    ],
)
def test_native_paste_ratio(
    version: str, name: str, ratio: int, first: list[int], second: list[int]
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
        "board_ratio_ppm": ratio,
        "pad_margins_nm": {"J1.1": first, "J2.1": second},
    }
