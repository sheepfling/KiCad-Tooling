"""Guard open-output candidate ownership and saved-report source replay."""

from __future__ import annotations

import ast
import json
import tomllib
from dataclasses import fields
from pathlib import Path
from typing import get_type_hints

import pytest

from kicad_tooling.hwrepo.design_lint_open_output_bias_candidates import (
    OpenOutputBiasCandidateInputs,
    scan_open_output_bias_candidates,
)
from kicad_tooling.hwrepo.design_lint_open_output_candidate_evidence import (
    OpenOutputBiasCandidate,
)
from kicad_tooling.hwrepo.design_lint_report_open_output_bias_validation import (
    OpenOutputBiasReportValidationInput,
    validate_open_output_bias_report_sources,
)
from kicad_tooling.hwrepo.design_lint_report_status_validation import (
    CURRENT_DESIGN_LINT_REPORT_SCHEMA_VERSION,
)
from kicad_tooling.hwrepo.design_lint_types import Candidate
from kicad_tooling.hwrepo.open_drain_heuristics import OpenOutputBiasGap
from tests.lint_architecture_support import has_frozen_slots_dataclass

pytestmark = [
    pytest.mark.design_lint,
    pytest.mark.evidence_lint,
    pytest.mark.power_lint,
    pytest.mark.architecture,
]

REPOSITORY = Path(__file__).resolve().parents[1]
HWREPO = REPOSITORY / "kicad_tooling" / "hwrepo"
FUNCTIONAL_TEST = "tests/test_design_lint_report_open_output_bias_replay.py"
ARCHITECTURE_TEST = "tests/test_design_lint_architecture_open_output_report.py"


def test_open_output_capability_has_separate_typed_owners() -> None:
    owners = (
        HWREPO / "design_lint_open_output_candidate_evidence.py",
        HWREPO / "design_lint_open_output_bias_candidates.py",
        HWREPO / "design_lint_report_open_output_bias_validation.py",
    )
    assert all(owner.is_file() for owner in owners)
    assert all(len(owner.read_text(encoding="utf-8").splitlines()) < 500 for owner in owners)
    assert has_frozen_slots_dataclass(OpenOutputBiasCandidateInputs)
    assert tuple(field.name for field in fields(OpenOutputBiasCandidateInputs)) == (
        "observed",
        "netlist_sha256",
    )
    assert get_type_hints(scan_open_output_bias_candidates)["inputs"] is (
        OpenOutputBiasCandidateInputs
    )
    assert issubclass(OpenOutputBiasCandidate, Candidate)
    assert has_frozen_slots_dataclass(OpenOutputBiasReportValidationInput)
    assert get_type_hints(validate_open_output_bias_report_sources)["inputs"] is (
        OpenOutputBiasReportValidationInput
    )


def test_open_output_is_separate_from_control_scan_and_reuses_one_predicate() -> None:
    control_tree = ast.parse(
        (HWREPO / "design_lint_control_candidates.py").read_text(encoding="utf-8")
    )
    control_imports = {
        alias.name
        for node in control_tree.body
        if isinstance(node, ast.ImportFrom)
        for alias in node.names
    }
    assert "open_output_bias_gaps" not in control_imports
    assert not any(
        isinstance(node, ast.Name) and node.id == "open_output_bias_gaps"
        for node in ast.walk(control_tree)
    )

    candidate_tree = ast.parse(
        (HWREPO / "design_lint_candidate_aggregation.py").read_text(encoding="utf-8")
    )
    assert any(
        isinstance(node, ast.Name) and node.id == "scan_open_output_bias_candidates"
        for node in ast.walk(candidate_tree)
    )
    replay_tree = ast.parse(
        (HWREPO / "design_lint_report_open_output_bias_validation.py").read_text(encoding="utf-8")
    )
    assert any(
        isinstance(node, ast.Name) and node.id == "scan_open_output_bias_candidates"
        for node in ast.walk(replay_tree)
    )

    catalog = json.loads((HWREPO / "design-lint-rules.json").read_text(encoding="utf-8"))
    owners = {
        rule["rule_id"]: rule["implementation_owner"]
        for rule in catalog["rules"]
        if rule["rule_id"]
        in {
            "signal.open_collector_input_without_visible_bias",
            "signal.open_emitter_input_without_visible_bias",
        }
    }
    assert owners == {
        "signal.open_collector_input_without_visible_bias": (
            "kicad_tooling.hwrepo.open_drain_heuristics#open_output_bias_gaps"
        ),
        "signal.open_emitter_input_without_visible_bias": (
            "kicad_tooling.hwrepo.open_drain_heuristics#open_output_bias_gaps"
        ),
    }
    assert OpenOutputBiasGap.__dataclass_params__.frozen
    assert CURRENT_DESIGN_LINT_REPORT_SCHEMA_VERSION == "60"


def test_open_output_replay_owners_have_direct_source_test_routes() -> None:
    config = tomllib.loads((REPOSITORY / "quality-gates.toml").read_text(encoding="utf-8"))
    relationships = {
        item["source"]: set(item["tests"])
        for item in config["checks"]["source_test_coverage"]["relationships"]
    }
    expected = {
        "kicad_tooling/hwrepo/open_drain_heuristics.py": {
            "tests/test_open_drain_heuristics.py",
            FUNCTIONAL_TEST,
        },
        "kicad_tooling/hwrepo/design_lint_open_output_candidate_evidence.py": {
            "tests/test_design_lint_control_candidate_evidence.py",
            FUNCTIONAL_TEST,
            ARCHITECTURE_TEST,
        },
        "kicad_tooling/hwrepo/design_lint_open_output_bias_candidates.py": {
            "tests/test_design_lint_control_candidate_evidence.py",
            FUNCTIONAL_TEST,
            ARCHITECTURE_TEST,
        },
        "kicad_tooling/hwrepo/design_lint_report_open_output_bias_validation.py": {
            FUNCTIONAL_TEST,
            ARCHITECTURE_TEST,
            "tests/test_design_lint_architecture_report_validation.py",
        },
        "kicad_tooling/hwrepo/design_lint_candidate_aggregation.py": {FUNCTIONAL_TEST},
        "kicad_tooling/hwrepo/netlist_candidate_report_source_models.py": {
            FUNCTIONAL_TEST,
            "tests/test_design_lint_report_return_domain_sources.py",
        },
        "kicad_tooling/hwrepo/design_lint_report_models.py": {FUNCTIONAL_TEST},
    }
    for owner, tests in expected.items():
        assert owner in relationships
        assert tests <= relationships[owner]
