"""Synthetic saved ERC exclusion parsing and source-bound review."""

from __future__ import annotations

import json
from dataclasses import replace
from pathlib import Path
from types import SimpleNamespace
from typing import cast

import pytest

from kicad_tooling.hwrepo.evidence import digest
from kicad_tooling.hwrepo.project_models import ProjectConfig, ProjectKind
from kicad_tooling.hwrepo.schematic_erc_exclusions import (
    ErcExclusionCandidate,
    schematic_erc_exclusion_candidates,
    schematic_erc_exclusions,
)

pytestmark = [pytest.mark.design_lint, pytest.mark.schematic_lint, pytest.mark.evidence_lint]

PROJECT = "demo.kicad_pro"
CONFIG = cast(
    ProjectConfig,
    SimpleNamespace(kind=ProjectKind.SCHEMATIC, project=PROJECT, kicad_version="10.0.5"),
)


def _document(records: list[object]) -> str:
    return json.dumps({"erc": {"erc_exclusions": records}})


def test_legacy_and_structured_exclusions_retain_identity(tmp_path: Path) -> None:
    document = _document(
        [
            "pin_not_connected|10|20|id|aux",
            ["power_pin_not_driven|30|40|id|aux", "Reviewed supply"],
            {"marker": {"error_type": "pin_not_driven", "items": ["id"]}, "comment": "External"},
        ]
    )
    project = tmp_path / PROJECT
    project.write_text(document, encoding="utf-8")
    candidates = schematic_erc_exclusion_candidates(tmp_path, CONFIG, {PROJECT: digest(project)})
    assert len(candidates) == 3
    assert all(item.rule_id == "schematic.erc_exclusion_present" for item in candidates)
    assert all(item.evidence["source_sha256"] == (digest(project),) for item in candidates)
    assert {item.evidence["exclusion_comment"][0] for item in candidates} == {
        "",
        "Reviewed supply",
        "External",
    }


@pytest.mark.parametrize(
    "records",
    (
        [""],
        [None],
        [["marker", 1]],
        [["marker", "", "extra"]],
        [{"marker": "id", "extra": 1}],
        ["same", "same"],
        [{}],
    ),
)
def test_invalid_records_do_not_silently_pass(records: list[object]) -> None:
    with pytest.raises(ValueError, match="exclusion"):
        schematic_erc_exclusions(_document(records))


def test_empty_exclusions_are_quiet_and_order_is_stable() -> None:
    assert schematic_erc_exclusions(_document([])) == ()
    first = [{"marker": {"b": 2, "a": 1}, "comment": "note"}, "legacy"]
    second = ["legacy", {"comment": "note", "marker": {"a": 1, "b": 2}}]
    assert schematic_erc_exclusions(_document(first)) == schematic_erc_exclusions(_document(second))


def test_changed_source_is_rejected(tmp_path: Path) -> None:
    project = tmp_path / PROJECT
    project.write_text(_document([]), encoding="utf-8")
    hashes = {PROJECT: digest(project)}
    project.write_text(_document(["marker"]), encoding="utf-8")
    with pytest.raises(ValueError, match="source-bound"):
        schematic_erc_exclusion_candidates(tmp_path, CONFIG, hashes)


def test_erc_settings_parse_only_source_bound_bytes(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    project = tmp_path / PROJECT
    project.parent.mkdir(parents=True, exist_ok=True)
    project.write_text(_document(["example"]), encoding="utf-8")

    def changed_read(path: Path):
        return b'{"erc":{"erc_exclusions":[]}}', path.stat()

    monkeypatch.setattr(
        "kicad_tooling.hwrepo.schematic_erc_settings.read_regular_bytes", changed_read
    )
    with pytest.raises(ValueError, match="changed during inspection"):
        schematic_erc_exclusion_candidates(tmp_path, CONFIG, {PROJECT: digest(project)})


def test_erc_exclusion_candidate_rejects_forged_source_and_projection(tmp_path: Path) -> None:
    project = tmp_path / PROJECT
    project.write_text(_document(["marker"]), encoding="utf-8")
    (candidate,) = schematic_erc_exclusion_candidates(tmp_path, CONFIG, {PROJECT: digest(project)})
    assert isinstance(candidate, ErcExclusionCandidate)
    source = candidate.source_evidence
    with pytest.raises(ValueError, match="source-bound settings"):
        replace(source, exclusion=replace(source.exclusion, marker="other"))
    with pytest.raises(ValueError, match="source projection"):
        replace(candidate, subject="other")
    with pytest.raises(ValueError, match="source projection"):
        replace(candidate, evidence={**candidate.evidence, "serialized_marker": ("other",)})
    with pytest.raises(ValueError, match="source projection"):
        replace(candidate, message="Approved")
