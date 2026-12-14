"""Exact-version native DRC fault/control matrix for differential-pair rules."""

from __future__ import annotations

import os
import shutil
from pathlib import Path

import pytest

from kicad_tooling.hwrepo.pcb_drc_rule_parser import read_native_pcb_drc_fixture_report
from tests.native_kicad_support import execute_kicad_cli
from tests.synthetic_design_lint_project import PINNED_NATIVE_KICAD_IMAGES

RULE_ID = "pcb.differential_pair_rule_coverage"
FIXTURES = Path(__file__).parent / "fixtures/design_lint/differential-pair"
PAIR_RULE_TYPES = frozenset(
    {
        "track_width",
        "diff_pair_gap_out_of_range",
        "skew_out_of_range",
        "diff_pair_uncoupled_length_too_long",
    }
)
CASES = {
    "control": frozenset(),
    "fault-width": frozenset({"track_width"}),
    "fault-gap": frozenset({"diff_pair_gap_out_of_range", "diff_pair_uncoupled_length_too_long"}),
    "fault-skew": frozenset({"skew_out_of_range", "diff_pair_uncoupled_length_too_long"}),
    "fault-uncoupled": frozenset({"diff_pair_uncoupled_length_too_long"}),
    "no-rules-skew": frozenset(),
    "no-rules-gap": frozenset(),
}

pytestmark = [
    pytest.mark.design_lint,
    pytest.mark.pcb_lint,
    pytest.mark.native_kicad,
    pytest.mark.slow,
    pytest.mark.design_lint_rule(rule_id=RULE_ID),
    pytest.mark.skipif(
        os.environ.get("KICAD_RUN_NATIVE_PCB_FIXTURES") != "1",
        reason="native PCB fixtures run in the digest-pinned package acceptance lane",
    ),
]


def _run_drc(image: str, case: str, run: str, root: Path) -> frozenset[str]:
    case_root = root / f"{case}-{run}"
    case_root.mkdir()
    shutil.copyfile(FIXTURES / f"{case}.kicad_pcb", case_root / "board.kicad_pcb")
    rules = FIXTURES / f"{case}.kicad_dru"
    if rules.is_file():
        shutil.copyfile(rules, case_root / "board.kicad_dru")

    report = case_root / "report.json"
    command = execute_kicad_cli(
        image,
        (
            "kicad-cli",
            "pcb",
            "drc",
            "--format",
            "json",
            "--severity-all",
            "--exit-code-violations",
            "--output",
            str(report),
            str(case_root / "board.kicad_pcb"),
        ),
        root,
        home_directory="kicad-differential-pair-rules",
    )
    assert command.error is None, command.model_dump_json(indent=2)
    assert command.returncode in {0, 5}, command.model_dump_json(indent=2)
    observed = read_native_pcb_drc_fixture_report(report)
    assert observed.kicad_version == image.split(":")[1].split("@")[0]
    return frozenset(observed.violation_types) & PAIR_RULE_TYPES


@pytest.mark.parametrize(("kicad_version", "image"), tuple(PINNED_NATIVE_KICAD_IMAGES.items()))
def test_native_differential_pair_geometry_matrix_repeats_on_pinned_kicad(
    tmp_path: Path,
    kicad_version: str,
    image: str,
) -> None:
    assert (FIXTURES / "no-rules-skew.kicad_pcb").read_bytes() == (
        FIXTURES / "fault-skew.kicad_pcb"
    ).read_bytes()
    assert (FIXTURES / "no-rules-gap.kicad_pcb").read_bytes() == (
        FIXTURES / "fault-gap.kicad_pcb"
    ).read_bytes()

    results = {case: _run_drc(image, case, "first", tmp_path) for case in CASES}
    for case, expected in CASES.items():
        assert results[case] == expected, (kicad_version, case, results[case])

    for case in ("fault-skew", "no-rules-skew"):
        repeated = _run_drc(image, case, "repeat", tmp_path)
        assert repeated == results[case], (kicad_version, case, repeated)
