"""Source-root inventory state and freshness behavior."""

from __future__ import annotations

from pathlib import Path
from typing import cast

import pytest

from kicad_tooling.hwrepo.evidence import digest
from kicad_tooling.hwrepo.project_source_hashes import (
    ProjectSourceInputState,
    ProjectSourceInventoryInput,
    capture_project_source_inventory,
    hash_project_sources,
    project_source_inventory_freshness_issues,
    project_source_inventory_issues,
)


def test_source_inventory_retains_hashes_and_detects_changed_content(tmp_path: Path) -> None:
    source = tmp_path / "projects/board/board.kicad_sch"
    source.parent.mkdir(parents=True)
    source.write_bytes(b"(kicad_sch original)")

    captured = capture_project_source_inventory(tmp_path, ("projects/board",))
    inventory = hash_project_sources(tmp_path, ("projects/board",))

    assert captured.state == "EVALUATED"
    assert captured.inventory == {"projects/board/board.kicad_sch": digest(source)}
    assert inventory == captured.inventory
    with pytest.raises(TypeError):
        inventory["projects/board/child.kicad_sch"] = "a" * 64  # type: ignore[index]
    assert (
        project_source_inventory_issues("board", captured, ("projects/board/board.kicad_sch",))
        == ()
    )

    source.write_bytes(b"(kicad_sch changed)")

    assert project_source_inventory_freshness_issues(tmp_path, "board", captured) == (
        "project board: source inventory changed during operation",
    )


def test_source_inventory_preserves_missing_and_unavailable_root_states(tmp_path: Path) -> None:
    missing = capture_project_source_inventory(tmp_path, ("projects/missing",))

    assert missing.state == "MISSING"
    assert missing.issue == "Declared source root is missing: projects/missing"

    not_directory = tmp_path / "projects/not-a-directory"
    not_directory.parent.mkdir()
    not_directory.write_text("file", encoding="utf-8")
    unavailable = capture_project_source_inventory(tmp_path, ("projects/not-a-directory",))

    assert unavailable.state == "UNAVAILABLE"
    assert unavailable.issue == "Declared source root is not available: projects/not-a-directory"


def test_evaluated_empty_source_root_has_a_valid_empty_inventory(tmp_path: Path) -> None:
    (tmp_path / "projects/empty").mkdir(parents=True)

    captured = capture_project_source_inventory(tmp_path, ("projects/empty",))

    assert captured.state == "EVALUATED"
    assert captured.inventory == {}
    assert captured.issue is None


def test_source_inventory_rejects_invalid_or_unexplained_availability_states() -> None:
    with pytest.raises(ValueError, match="Unsupported project source inventory state"):
        ProjectSourceInventoryInput(
            (), cast(ProjectSourceInputState, "INVALID"), {}, "unknown capture state"
        )

    with pytest.raises(ValueError, match="require non-empty declared roots"):
        ProjectSourceInventoryInput((), "EVALUATED", {}, None)

    with pytest.raises(ValueError, match="non-empty issue"):
        ProjectSourceInventoryInput((), "UNAVAILABLE", {}, "  ")


def test_disappearing_source_root_is_classified_without_parsing_error_text(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    source_root = tmp_path / "projects/board"
    source_root.mkdir(parents=True)

    def remove_then_fail(root: Path, source_roots: tuple[str, ...]) -> dict[str, str]:
        source_root.rmdir()
        raise ValueError("arbitrary failure detail")

    monkeypatch.setattr(
        "kicad_tooling.hwrepo.project_source_hashes.hash_project_sources", remove_then_fail
    )

    captured = capture_project_source_inventory(tmp_path, ("projects/board",))

    assert captured.state == "MISSING"
    assert captured.issue == "arbitrary failure detail"
