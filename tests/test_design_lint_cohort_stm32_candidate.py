"""Opt-in runtime comparison for the pinned STM32 CubeMX cohort parser."""

from __future__ import annotations

import hashlib
import importlib.util
import json
import os
import subprocess
import sys
from pathlib import Path
from types import MappingProxyType, ModuleType

import pytest

from kicad_tooling.hwrepo.stm32_pin_map import parse_cubemx_ioc

pytestmark = [pytest.mark.design_lint, pytest.mark.interface_lint]
_ROOT = Path(__file__).resolve().parents[1]
_FIXTURES = _ROOT / "tests/fixtures/design_lint/stm32-pin-map"
_SOURCE_HASHES = MappingProxyType(
    {
        "ioc.py": "6926aa6a34f20576fd433898cc8e4fdfb9da5dd06aee3ff307decc5b22013c84",
        "compare.py": "24f10fc5e494c9ec5671dae1b1ea4341712ad0111ac020ab314e7cbb73574a15",
    }
)


def _candidate_modules() -> tuple[ModuleType, ModuleType]:
    source_root = os.environ.get("KICAD_STM32_PIN_CHECKER_ROOT")
    if not source_root:
        pytest.skip("set KICAD_STM32_PIN_CHECKER_ROOT to the pinned cohort checkout")
    root = Path(source_root)
    modules: list[ModuleType] = []
    for name, expected_hash in _SOURCE_HASHES.items():
        source = root / name
        content = source.read_bytes()
        assert hashlib.sha256(content).hexdigest() == expected_hash, (
            f"{name} does not match the LINT-031 pinned source"
        )
        spec = importlib.util.spec_from_file_location(f"cohort_stm32_{name[:-3]}", source)
        assert spec is not None and spec.loader is not None
        module = importlib.util.module_from_spec(spec)
        previous = sys.dont_write_bytecode
        try:
            sys.dont_write_bytecode = True
            spec.loader.exec_module(module)
        finally:
            sys.dont_write_bytecode = previous
        modules.append(module)
    return modules[0], modules[1]


@pytest.mark.cohort_trial
def test_candidate_pin_suffix_collisions_are_order_dependent() -> None:
    candidate_ioc, candidate_compare = _candidate_modules()
    forward_path = _FIXTURES / "suffix-conflict-forward.ioc"
    reverse_path = _FIXTURES / "suffix-conflict-reversed.ioc"
    forward = candidate_ioc.parse_ioc(forward_path)
    reverse = candidate_ioc.parse_ioc(reverse_path)
    hardware = {"PA13": "SYS_JTMS-SWDIO"}
    forward_status = candidate_compare.compare(hardware, forward, [])[0][0]
    reverse_status = candidate_compare.compare(hardware, reverse, [])[0][0]
    local_forward = parse_cubemx_ioc(forward_path.read_bytes())
    local_reverse = parse_cubemx_ioc(reverse_path.read_bytes())

    assert (forward_status, reverse_status) == ("WARNING", "OK")
    assert len(local_forward.issues) == len(local_reverse.issues) == 1
    assert all(
        "both identify PA13" in issue for issue in (*local_forward.issues, *local_reverse.issues)
    )


@pytest.mark.cohort_trial
def test_candidate_ignores_escaped_pin_key_supported_by_local_parser() -> None:
    candidate_ioc, _ = _candidate_modules()
    fixture = _FIXTURES / "escaped-pin-key.ioc"
    candidate = candidate_ioc.parse_ioc(fixture)
    local = parse_cubemx_ioc(fixture.read_bytes())

    assert candidate == {}
    assert local.issues == ()
    assert local.pins["ph0"].port_pin == "PH0"


@pytest.mark.cohort_trial
def test_stm32_trial_produces_reproducible_measurement(tmp_path: Path) -> None:
    from kicad_tooling.hwrepo.cohort_measurement_models import CohortMeasurement
    from kicad_tooling.hwrepo.cohort_measurement_summary import summarize_cohort_measurement
    from kicad_tooling.hwrepo.cohort_review_evidence import CohortReviewEvidence
    from kicad_tooling.hwrepo.evidence import digest_bytes

    candidate_ioc, candidate_compare = _candidate_modules()
    root = Path(os.environ["KICAD_STM32_PIN_CHECKER_ROOT"])
    candidate_commit = subprocess.check_output(
        ["git", "-C", str(root), "rev-parse", "HEAD"], text=True
    ).strip()
    assert candidate_commit == "f0018b5b4334caa5eeb619f9c0059dd7ae4363eb"
    baseline_commit = subprocess.check_output(
        ["git", "-C", str(_ROOT), "rev-parse", "HEAD"], text=True
    ).strip()
    cases = (
        ("forward", "suffix-conflict-forward.ioc", "fault"),
        ("reverse", "suffix-conflict-reversed.ioc", "fault"),
        ("escaped", "escaped-pin-key.ioc", "control"),
    )
    sources = []
    mutations = []
    observations = []
    for case_id, filename, kind in cases:
        path = _FIXTURES / filename
        content = path.read_bytes()
        sources.append({"id": case_id, "sha256": hashlib.sha256(content).hexdigest()})
        local = parse_cubemx_ioc(content)
        candidate = candidate_ioc.parse_ioc(path)
        if kind == "fault":
            # A collision is a fault even when the candidate's final row matches.
            hardware = {"PA13": "SYS_JTMS-SWDIO"}
            status = candidate_compare.compare(hardware, candidate, [])[0][0]
            observed = "quiet" if status == "OK" else "prompt"
            assert len(local.issues) == 1
        else:
            status = "not-compared"
            observed = "unavailable" if not candidate else "prompt" if local.issues else "quiet"
            assert local.pins["ph0"].port_pin == "PH0"
        observations.append(
            {
                "id": case_id,
                "candidate_status": status,
                "local_issues": len(local.issues),
                "candidate_pins": len(candidate),
            }
        )
        mutations.append(
            {
                "id": case_id,
                "case": kind,
                "expected": "prompt" if kind == "fault" else "quiet",
                "observed": observed,
                "baseline_observed": "prompt" if local.issues else "quiet",
            }
        )
    identity = {
        "baseline_commit": baseline_commit,
        "candidate_commit": candidate_commit,
        "source_commit": baseline_commit,
        "sources": sources,
    }
    structured = CohortReviewEvidence.model_validate_json(
        json.dumps(
            {
                "measurement_id": "stm32-parser-synthetic",
                "run_identity": identity,
                "mutations": mutations,
            }
        )
    )
    evidence = tmp_path / "review-evidence.json"
    evidence.write_text(structured.model_dump_json(indent=2), encoding="utf-8")
    record = CohortMeasurement.model_validate_json(
        json.dumps(
            {
                "measurement_id": "stm32-parser-synthetic",
                "baseline_revision": baseline_commit,
                "candidate_revision": candidate_commit,
                "permission_basis": "Tooling-owned synthetic fixtures; public pinned candidate",
                "evidence_sha256": digest_bytes(evidence.read_bytes()),
                "run_identity": identity,
                "mutations": mutations,
            }
        )
    )
    assert structured.matches(record)
    summary = summarize_cohort_measurement(record)
    assert summary["supported_prompted"] == 0
    assert summary["seeded_mutations"]["fault:miss"] == 1
    assert summary["seeded_mutations"]["fault:pass"] == 1
    assert summary["seeded_mutations"]["control:unavailable"] == 1
    assert summary["paired_mutations"]["fault_both"] == 1
    assert summary["paired_mutations"]["fault_baseline_only"] == 1
    assert summary["paired_mutations"]["unpaired"] == 1
    output = os.environ.get("KICAD_COHORT_MEASUREMENT_OUTPUT")
    if output:
        destination = Path(output)
        destination.mkdir(parents=True, exist_ok=True)
        (destination / "review-evidence.json").write_bytes(evidence.read_bytes())
        (destination / "observations.json").write_text(
            json.dumps(observations, sort_keys=True, indent=2), encoding="utf-8"
        )
        (destination / "measurement.json").write_text(
            record.model_dump_json(indent=2), encoding="utf-8"
        )
        (destination / "summary.json").write_text(
            json.dumps(summary, indent=2, sort_keys=True), encoding="utf-8"
        )
        verified = subprocess.run(
            [
                sys.executable,
                "-I",
                "-m",
                "kicad_tooling.hwrepo.cohort_measurement",
                str(destination / "measurement.json"),
                "--evidence",
                str(destination / "review-evidence.json"),
                "--structured-evidence",
            ],
            capture_output=True,
            text=True,
            check=True,
        )
        assert json.loads(verified.stdout) == summary
