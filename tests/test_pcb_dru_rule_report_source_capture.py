"""Typed source capture for custom PCB DRC report replay."""

from __future__ import annotations

from pathlib import Path
from types import SimpleNamespace
from typing import cast

import pytest

from kicad_tooling.hwrepo import pcb_dru_rule_report_source_capture as capture
from kicad_tooling.hwrepo.evidence import digest
from kicad_tooling.hwrepo.pcb_dru_rule_report_source_capture import (
    capture_pcb_dru_rule_report_source_scan,
)
from kicad_tooling.hwrepo.pcb_dru_rule_report_source_models import (
    PcbDruRuleReportSourceScan,
)
from kicad_tooling.hwrepo.project_models import ProjectConfig, ProjectKind

pytestmark = [pytest.mark.design_lint, pytest.mark.pcb_lint, pytest.mark.evidence_lint]

PROJECT_PATH = "projects/controller.kicad_pro"
RULES_PATH = "projects/controller.kicad_dru"
BOARD_PATH = "projects/controller.kicad_pcb"
VARIABLE_RULE = (
    '(version 1)\n(rule "SyntheticSeverity" (severity ${MODE}) '
    "(constraint edge_clearance (min 1mm)))\n"
)
CONFLICTING_RULE = (
    '(version 1)\n(rule "SyntheticTrackWidth" (severity error) '
    "(severity warning) (constraint track_width (min 0.4mm)))\n"
)


def _config(
    *,
    kind: ProjectKind = ProjectKind.PCB,
    kicad_version: str = "10.0.5",
) -> ProjectConfig:
    return cast(
        ProjectConfig,
        SimpleNamespace(
            kind=kind,
            project=PROJECT_PATH,
            kicad_version=kicad_version,
        ),
    )


def _write_source(root: Path, relative: str, content: bytes) -> Path:
    path = root / relative
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_bytes(content)
    return path


def test_absent_and_authored_empty_rule_files_remain_distinct(tmp_path: Path) -> None:
    absent = capture_pcb_dru_rule_report_source_scan(tmp_path, _config(), {})
    rules = _write_source(tmp_path, RULES_PATH, b"(version 1)\n")
    authored_empty = capture_pcb_dru_rule_report_source_scan(
        tmp_path,
        _config(),
        {RULES_PATH: digest(rules)},
    )

    assert absent.state == "ABSENT"
    assert absent.rule_source_sha256 is None
    assert authored_empty.state == "SOURCE_BOUND"
    assert authored_empty.rule_source_sha256 == authored_empty.rule_source_observed_sha256
    assert authored_empty.rule_declarations == ()


def test_capture_retains_ordered_declarations_and_round_trips_strictly(tmp_path: Path) -> None:
    rules = _write_source(tmp_path, RULES_PATH, CONFLICTING_RULE.encode())

    scan = capture_pcb_dru_rule_report_source_scan(
        tmp_path,
        _config(),
        {RULES_PATH: digest(rules)},
    )
    restored = PcbDruRuleReportSourceScan.model_validate_json(scan.model_dump_json(), strict=True)

    assert scan.state == "SOURCE_BOUND"
    assert scan.rule_declarations[0].ordinal == 1
    assert scan.rule_declarations[0].name == "SyntheticTrackWidth"
    assert scan.rule_declarations[0].severity_clauses == (
        ("severity", "error"),
        ("severity", "warning"),
    )
    assert restored == scan


def test_supported_variable_rules_bind_exact_project_and_board_sources(
    tmp_path: Path,
) -> None:
    rules = _write_source(tmp_path, RULES_PATH, VARIABLE_RULE.encode())
    project = _write_source(tmp_path, PROJECT_PATH, b"{}\n")
    board = _write_source(tmp_path, BOARD_PATH, b"(kicad_pcb (version 20250114))\n")
    source_hashes = {
        RULES_PATH: digest(rules),
        PROJECT_PATH: digest(project),
        BOARD_PATH: digest(board),
    }

    scan = capture_pcb_dru_rule_report_source_scan(tmp_path, _config(), source_hashes)

    assert scan.state == "SOURCE_BOUND"
    assert scan.variable_names == ("MODE",)
    assert scan.project_source is not None
    assert scan.board_source is not None
    assert scan.project_source.source_path == PROJECT_PATH
    assert scan.project_source.source_sha256 == source_hashes[PROJECT_PATH]
    assert scan.board_source.source_path == BOARD_PATH
    assert scan.board_source.source_sha256 == source_hashes[BOARD_PATH]


def test_unsupported_version_retains_variables_without_claiming_resolution(
    tmp_path: Path,
) -> None:
    rules = _write_source(tmp_path, RULES_PATH, VARIABLE_RULE.encode())

    scan = capture_pcb_dru_rule_report_source_scan(
        tmp_path,
        _config(kicad_version="11.0.0"),
        {RULES_PATH: digest(rules)},
    )

    assert scan.state == "UNSUPPORTED_KICAD_VERSION"
    assert scan.rule_declarations[0].name == "SyntheticSeverity"
    assert scan.variable_names == ("MODE",)
    assert scan.project_source is None
    assert scan.board_source is None


def test_missing_inventory_changed_and_malformed_inputs_are_explicit(
    tmp_path: Path,
) -> None:
    rules = _write_source(tmp_path, RULES_PATH, CONFLICTING_RULE.encode())
    observed_digest = digest(rules)
    missing = capture_pcb_dru_rule_report_source_scan(tmp_path, _config(), {})
    changed = capture_pcb_dru_rule_report_source_scan(
        tmp_path,
        _config(),
        {RULES_PATH: "0" * 64},
    )
    rules.write_bytes(b"\xff")
    malformed = capture_pcb_dru_rule_report_source_scan(
        tmp_path,
        _config(),
        {RULES_PATH: digest(rules)},
    )

    assert missing.state == "MISSING_FROM_SOURCE_INVENTORY"
    assert missing.rule_source_observed_sha256 == observed_digest
    assert changed.state == "SOURCE_CHANGED"
    assert changed.rule_source_sha256 == "0" * 64
    assert malformed.state == "MALFORMED"
    assert malformed.failure_code == "decode_failed"


def test_missing_paired_source_inventory_blocks_variable_capture(tmp_path: Path) -> None:
    rules = _write_source(tmp_path, RULES_PATH, VARIABLE_RULE.encode())
    project = _write_source(tmp_path, PROJECT_PATH, b"{}\n")
    _write_source(tmp_path, BOARD_PATH, b"(kicad_pcb (version 20250114))\n")

    scan = capture_pcb_dru_rule_report_source_scan(
        tmp_path,
        _config(),
        {RULES_PATH: digest(rules), PROJECT_PATH: digest(project)},
    )

    assert scan.state == "MISSING_FROM_SOURCE_INVENTORY"
    assert scan.failure_source_path == BOARD_PATH
    assert scan.failure_code == "missing_from_source_inventory"
    assert scan.rule_declarations[0].name == "SyntheticSeverity"


def test_unstable_uncatalogued_source_is_not_misreported_as_changed(
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    _write_source(tmp_path, RULES_PATH, CONFLICTING_RULE.encode())

    def fail_stable_read(path: Path) -> object:
        raise ValueError(f"{path}: File changed while reading")

    monkeypatch.setattr(capture, "read_regular_bytes", fail_stable_read)

    scan = capture.capture_pcb_dru_rule_report_source_scan(tmp_path, _config(), {})

    assert scan.state == "MALFORMED"
    assert scan.failure_code == "read_failed"


def test_unstable_uncatalogued_variable_input_is_a_typed_capture_failure(
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    rules = _write_source(tmp_path, RULES_PATH, VARIABLE_RULE.encode())
    project = _write_source(tmp_path, PROJECT_PATH, b"{}\n")
    board = _write_source(tmp_path, BOARD_PATH, b"(kicad_pcb (version 20250114))\n")
    source_hashes = {RULES_PATH: digest(rules), PROJECT_PATH: digest(project)}
    read_digest = capture.digest_regular_file

    def digest_with_unstable_board(path: Path) -> object:
        if path == board:
            raise ValueError(f"{path}: File changed while reading")
        return read_digest(path)

    monkeypatch.setattr(capture, "digest_regular_file", digest_with_unstable_board)

    scan = capture.capture_pcb_dru_rule_report_source_scan(tmp_path, _config(), source_hashes)

    assert scan.state == "MALFORMED"
    assert scan.failure_source_path == BOARD_PATH
    assert scan.failure_code == "read_failed"
