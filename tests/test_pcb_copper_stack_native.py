"""Compare saved nominal thickness with the pinned native KiCad reader."""

import json
import os
import subprocess
from pathlib import Path

import pytest

from tests.synthetic_design_lint_project import PINNED_NATIVE_KICAD_IMAGES

RULE_ID = "pcb.copper_stack_mismatch"
FIXTURES = Path(__file__).parent / "fixtures/design_lint/pcb-copper-stack"
pytestmark = [
    pytest.mark.design_lint,
    pytest.mark.pcb_lint,
    pytest.mark.native_kicad,
    pytest.mark.slow,
    pytest.mark.design_lint_rule(rule_id=RULE_ID),
    pytest.mark.skipif(
        os.environ.get("KICAD_RUN_NATIVE_PCB_COPPER_STACK_FIXTURES") != "1",
        reason="native board thickness fixtures use pinned KiCad containers",
    ),
]


@pytest.mark.parametrize("version", tuple(PINNED_NATIVE_KICAD_IMAGES))
@pytest.mark.parametrize(
    ("name", "expected"),
    [
        ("two", ["F.Cu", "B.Cu"]),
        ("four", ["F.Cu", "In1.Cu", "In2.Cu", "B.Cu"]),
    ],
)
def test_native_copper_stack(version: str, name: str, expected: list[str]) -> None:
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
    payload = json.loads(result.stdout.strip().splitlines()[-1])
    assert payload == {"version": version, "layers": expected}
