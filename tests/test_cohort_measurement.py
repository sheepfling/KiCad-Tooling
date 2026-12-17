"""Deterministic cohort summaries preserve evidence-class boundaries."""

import json
import subprocess
import sys
from pathlib import Path

import pytest
from pydantic import ValidationError

from kicad_tooling.hwrepo.cohort_measurement_models import (
    CohortMeasurement,
    CohortMutation,
    CohortUnit,
)
from kicad_tooling.hwrepo.cohort_measurement_summary import summarize_cohort_measurement
from kicad_tooling.hwrepo.cohort_review_evidence import CohortReviewEvidence
from kicad_tooling.hwrepo.evidence import digest

pytestmark = [pytest.mark.design_lint, pytest.mark.evidence_lint]


def _record(units=(), mutations=(), sha="a" * 64):
    return CohortMeasurement(
        measurement_id="synthetic",
        baseline_revision="baseline",
        candidate_revision="candidate",
        permission_basis="Tooling-owned synthetic inputs",
        evidence_sha256=sha,
        units=units,
        mutations=mutations,
    )


def test_summary_keeps_review_and_seeded_evidence_separate():
    units = (
        CohortUnit(
            id="a",
            applicability="supported",
            baseline="quiet",
            candidate="prompt",
            disposition="actionable_policy_gap",
            baseline_minutes=4,
            assisted_minutes=2,
        ),
        CohortUnit(
            id="b",
            applicability="supported",
            baseline="prompt",
            candidate="prompt",
            disposition="baseline_duplicate",
        ),
        CohortUnit(id="c", applicability="supported", baseline="quiet", candidate="prompt"),
        CohortUnit(id="d", applicability="supported", baseline="prompt", candidate="quiet"),
        CohortUnit(
            id="e", applicability="unsupported", baseline="unavailable", candidate="unavailable"
        ),
    )
    mutations = (
        CohortMutation(id="fault", case="fault", expected="prompt", observed="prompt"),
        CohortMutation(id="control", case="control", expected="quiet", observed="prompt"),
    )
    result = summarize_cohort_measurement(_record(units, mutations))
    assert result["unique_actionable_prompts"] == 1
    assert result["baseline_only_prompts"] == 1
    assert result["false_prompt_rate"] is None
    assert result["supported_non_findings"] == 1
    assert result["seeded_mutations"]["fault:pass"] == 1
    assert result["seeded_mutations"]["control:miss"] == 1
    assert result["paired_timing"] == {
        "units": 1,
        "baseline_mean_minutes": 4,
        "assisted_mean_minutes": 2,
    }


def test_resolved_prompt_rate_and_empty_denominator():
    unit = CohortUnit(
        id="a",
        applicability="supported",
        baseline="quiet",
        candidate="prompt",
        disposition="documented_no_action",
    )
    assert summarize_cohort_measurement(_record((unit,)))["false_prompt_rate"] == 1
    assert summarize_cohort_measurement(_record())["false_prompt_rate"] is None
    with pytest.raises(ValidationError, match="unique"):
        _record((unit, unit))


@pytest.mark.parametrize(
    "changes",
    (
        {"candidate": "quiet", "disposition": "actionable_policy_gap"},
        {"candidate": "prompt", "disposition": "baseline_duplicate"},
        {"candidate": "prompt", "baseline_minutes": 1},
        {"candidate": "prompt", "applicability": "DNP"},
    ),
)
def test_inconsistent_records_are_rejected(changes):
    values = {"id": "a", "applicability": "supported", "baseline": "quiet", "candidate": "quiet"}
    with pytest.raises(ValidationError):
        CohortUnit(**(values | changes))


def test_cli_checks_local_evidence_digest(tmp_path: Path):
    evidence = tmp_path / "review.json"
    evidence.write_text("synthetic review", encoding="utf-8")
    record = tmp_path / "measurement.json"
    record.write_text(_record(sha=digest(evidence)).model_dump_json(), encoding="utf-8")
    command = [
        sys.executable,
        "-I",
        "-m",
        "kicad_tooling.hwrepo.cohort_measurement",
        str(record),
        "--evidence",
        str(evidence),
    ]
    result = subprocess.run(command, capture_output=True, text=True, check=True)
    assert json.loads(result.stdout)["measurement_id"] == "synthetic"
    evidence.write_text("changed", encoding="utf-8")
    result = subprocess.run(command, capture_output=True, text=True, check=False)
    assert result.returncode != 0 and "SHA-256" in result.stderr


def test_paired_mutations_distinguish_incremental_and_unavailable():
    mutations = (
        CohortMutation(
            id="a", case="fault", expected="prompt", observed="prompt", baseline_observed="quiet"
        ),
        CohortMutation(
            id="b", case="fault", expected="prompt", observed="quiet", baseline_observed="prompt"
        ),
        CohortMutation(
            id="c", case="control", expected="quiet", observed="prompt", baseline_observed="quiet"
        ),
        CohortMutation(
            id="d",
            case="control",
            expected="quiet",
            observed="unavailable",
            baseline_observed="quiet",
        ),
    )
    paired = summarize_cohort_measurement(_record(mutations=mutations))["paired_mutations"]
    assert paired["fault_candidate_only"] == 1
    assert paired["fault_baseline_only"] == 1
    assert paired["control_candidate_only_prompt"] == 1
    assert paired["unpaired"] == 1


def test_measurement_revisions_must_match_run_identity():
    identity = {
        "baseline_commit": "a" * 40,
        "candidate_commit": "b" * 40,
        "sources": ({"id": "synthetic", "sha256": "c" * 64},),
    }
    data = _record().model_dump() | {"run_identity": identity}
    with pytest.raises(ValidationError, match="revisions must match"):
        CohortMeasurement.model_validate(data)
    data.update(baseline_revision="a" * 40, candidate_revision="b" * 40)
    assert CohortMeasurement.model_validate(data).run_identity is not None


def test_structured_evidence_binds_rows_and_identity(tmp_path: Path):
    identity = {
        "baseline_commit": "a" * 40,
        "candidate_commit": "b" * 40,
        "sources": ({"id": "synthetic", "sha256": "c" * 64},),
    }
    unit = CohortUnit(
        id="one",
        applicability="supported",
        baseline="quiet",
        candidate="prompt",
        disposition="actionable_policy_gap",
    )
    evidence = CohortReviewEvidence.model_validate(
        {"measurement_id": "synthetic", "run_identity": identity, "units": (unit,)}
    )
    evidence_path = tmp_path / "evidence.json"
    evidence_path.write_text(evidence.model_dump_json(), encoding="utf-8")
    record = CohortMeasurement.model_validate(
        _record(sha=digest(evidence_path)).model_dump()
        | {
            "baseline_revision": "a" * 40,
            "candidate_revision": "b" * 40,
            "run_identity": identity,
            "units": (unit,),
        }
    )
    assert evidence.matches(record)
    record_path = tmp_path / "record.json"
    record_path.write_text(record.model_dump_json(), encoding="utf-8")
    command = [
        sys.executable,
        "-I",
        "-m",
        "kicad_tooling.hwrepo.cohort_measurement",
        str(record_path),
        "--evidence",
        str(evidence_path),
        "--structured-evidence",
    ]
    subprocess.run(command, capture_output=True, check=True)
    record_path.write_text(
        record.model_copy(update={"units": ()}).model_dump_json(), encoding="utf-8"
    )
    result = subprocess.run(command, capture_output=True, text=True, check=False)
    assert result.returncode != 0 and "does not match" in result.stderr


@pytest.mark.parametrize("link_target", ("record", "evidence"))
def test_cli_rejects_symlink_inputs(tmp_path: Path, link_target: str):
    evidence = tmp_path / "evidence.json"
    evidence.write_text("synthetic", encoding="utf-8")
    record = tmp_path / "record.json"
    record.write_text(_record(sha=digest(evidence)).model_dump_json(), encoding="utf-8")
    link = tmp_path / "link.json"
    link.symlink_to(record if link_target == "record" else evidence)
    result = subprocess.run(
        [
            sys.executable,
            "-I",
            "-m",
            "kicad_tooling.hwrepo.cohort_measurement",
            str(link if link_target == "record" else record),
            "--evidence",
            str(link if link_target == "evidence" else evidence),
        ],
        capture_output=True,
        text=True,
        check=False,
    )
    assert result.returncode != 0 and "without symlinks" in result.stderr


def test_paired_rates_exclude_unavailable_and_empty_denominators():
    rows = (
        CohortMutation(
            id="a", case="fault", expected="prompt", observed="prompt", baseline_observed="quiet"
        ),
        CohortMutation(
            id="b", case="fault", expected="prompt", observed="quiet", baseline_observed="prompt"
        ),
        CohortMutation(
            id="c",
            case="fault",
            expected="prompt",
            observed="unavailable",
            baseline_observed="prompt",
        ),
        CohortMutation(id="d", case="control", expected="quiet", observed="quiet"),
    )
    metrics = summarize_cohort_measurement(_record(mutations=rows))["paired_mutation_metrics"]
    assert metrics["fault"] == {
        "total": 3,
        "paired": 2,
        "unpaired": 1,
        "baseline_prompt_rate": 0.5,
        "candidate_prompt_rate": 0.5,
        "prompt_rate_delta": 0,
    }
    assert metrics["control"]["paired"] == 0
    assert metrics["control"]["candidate_prompt_rate"] is None
