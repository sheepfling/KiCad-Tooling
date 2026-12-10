"""Small retained measured-run pairs shared by comparison regression suites."""

from __future__ import annotations

from pathlib import Path

from kicad_tooling.hwrepo.measured_series import import_measured_series


def import_measured_pair(
    root: Path,
    island: Path,
    *,
    candidate_unit: str = "V",
    baseline_csv: str = "t,v\n0,1.0000000000000000001\n1,2\n2,3\n",
    candidate_csv: str = "t,v\n10,2\n11,4\n12,6\n",
) -> tuple[Path, Path]:
    first = island / "docs/baseline.csv"
    second = island / "docs/candidate.csv"
    first.write_text(baseline_csv, encoding="utf-8")
    second.write_text(candidate_csv, encoding="utf-8")
    baseline = import_measured_series(
        root, "controller", first, "t", "s", ("v=V",), Path("build/measured-series/baseline")
    )
    candidate = import_measured_series(
        root,
        "controller",
        second,
        "t",
        "s",
        (f"v={candidate_unit}",),
        Path("build/measured-series/candidate"),
    )
    if baseline.status != "PASS" or candidate.status != "PASS":
        raise AssertionError("Synthetic measured-run imports must pass")
    return (
        Path(baseline.output_directory) / "measured-series.json",
        Path(candidate.output_directory) / "measured-series.json",
    )
