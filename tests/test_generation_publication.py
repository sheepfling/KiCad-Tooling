"""Generation output publication rolls back stale or incomplete writes."""

from __future__ import annotations

import shutil
import stat
from pathlib import Path

import pytest

from kicad_tooling.hwrepo import generation, generation_output_inputs
from kicad_tooling.hwrepo.contracts import repo_path
from tests.support import reference_root


def _workspace(tmp_path: Path) -> Path:
    root = tmp_path / "repository"
    shutil.copytree(
        reference_root(),
        root,
        ignore=shutil.ignore_patterns(".git", "build", "__pycache__"),
    )
    return root


def _files(root: Path) -> dict[str, bytes]:
    return {
        path.relative_to(root).as_posix(): path.read_bytes()
        for path in root.rglob("*")
        if path.is_file()
    }


def _directories(root: Path) -> set[str]:
    return {path.relative_to(root).as_posix() for path in root.rglob("*") if path.is_dir()}


def _seed_one_output(root: Path, destination: Path) -> tuple[str, bytes]:
    outputs = generation.expected_outputs(root)
    name = min(outputs)
    path = repo_path(destination, name)
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_bytes(b"pre-existing generated output")
    return name, path.read_bytes()


def test_source_change_after_publication_restores_existing_outputs(
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    root = _workspace(tmp_path)
    destination = tmp_path / "review"
    destination.mkdir()
    seeded_name, seeded_bytes = _seed_one_output(root, destination)
    previous_directories = _directories(destination)
    original_check = generation.require_generation_output_inputs_current
    checks = 0

    def change_source_on_postcheck(
        root: Path, inputs: generation_output_inputs.GenerationOutputInputs
    ) -> None:
        nonlocal checks
        checks += 1
        if checks == 2:
            source = repo_path(root, inputs.catalog_inputs.parts.source.path)
            source.write_bytes(source.read_bytes() + b"\n")
        original_check(root, inputs)

    monkeypatch.setattr(
        generation, "require_generation_output_inputs_current", change_source_on_postcheck
    )

    with pytest.raises(ValueError, match="changed during operation"):
        generation.generate(root, output=destination)

    assert checks == 2
    assert _files(destination) == {seeded_name: seeded_bytes}
    assert _directories(destination) == previous_directories
    assert not tuple(destination.rglob("*.tmp"))


def test_product_supporting_file_change_after_publication_rolls_back_outputs(
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    root = _workspace(tmp_path)
    destination = tmp_path / "review"
    destination.mkdir()
    seeded_name, seeded_bytes = _seed_one_output(root, destination)
    previous_directories = _directories(destination)
    original_check = generation.require_generation_output_inputs_current
    checks = 0
    support_path: Path | None = None
    original_support: bytes | None = None

    def change_support_on_postcheck(
        source_root: Path, inputs: generation_output_inputs.GenerationOutputInputs
    ) -> None:
        nonlocal checks, support_path, original_support
        checks += 1
        if checks == 2:
            support = next(
                item
                for capture in inputs.repository.product_supporting_files.values()
                for item in capture.files
                if item.identity is not None
            )
            support_path = repo_path(source_root, support.path)
            original_support = support_path.read_bytes()
            support_path.write_bytes(original_support + b"\nchanged during generation\n")
        original_check(source_root, inputs)

    monkeypatch.setattr(
        generation, "require_generation_output_inputs_current", change_support_on_postcheck
    )

    with pytest.raises(ValueError, match="Product supporting files changed during operation"):
        generation.generate(root, output=destination)

    assert checks == 2
    assert support_path is not None and original_support is not None
    support_path.write_bytes(original_support)
    assert _files(destination) == {seeded_name: seeded_bytes}
    assert _directories(destination) == previous_directories
    assert not tuple(destination.rglob("*.tmp"))


def test_mid_publication_write_failure_restores_prior_inventory(
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    root = _workspace(tmp_path)
    destination = tmp_path / "review"
    destination.mkdir()
    seeded_name, seeded_bytes = _seed_one_output(root, destination)
    seeded_path = repo_path(destination, seeded_name)
    seeded_mode = stat.S_IMODE(seeded_path.stat().st_mode)
    previous_directories = _directories(destination)
    replace = generation._replace_generation_output
    writes = 0

    def fail_second_write(path: Path, content: bytes) -> None:
        nonlocal writes
        writes += 1
        if writes == 2:
            raise OSError("simulated generation write failure")
        replace(path, content)

    monkeypatch.setattr(generation, "_replace_generation_output", fail_second_write)

    with pytest.raises(OSError, match="simulated generation write failure"):
        generation.generate(root, output=destination)

    assert writes == 3
    assert _files(destination) == {seeded_name: seeded_bytes}
    assert stat.S_IMODE(seeded_path.stat().st_mode) == seeded_mode
    assert _directories(destination) == previous_directories
    assert not tuple(destination.rglob("*.tmp"))
