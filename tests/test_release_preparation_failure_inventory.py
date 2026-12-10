"""Retained release outputs have an explicit typed inventory capture status."""

from __future__ import annotations

import hashlib
from pathlib import Path

import pytest

from kicad_tooling.hwrepo import release_preparation_failure
from kicad_tooling.hwrepo.contracts import read_model
from kicad_tooling.hwrepo.release_operation_models import (
    ReleasePreparationFailureReceipt,
    ReleasePreparationRequest,
)
from kicad_tooling.hwrepo.source_state_models import SourceState

pytestmark = pytest.mark.architecture


def _output_tree(root: Path) -> Path:
    output = root / "build/releases/candidate-failure"
    output.mkdir(parents=True)
    (output / "native-command.json").write_text('{"returncode": 1}')
    return output


def _request() -> ReleasePreparationRequest:
    return ReleasePreparationRequest(
        release_id="candidate-failure",
        project_ids=("controller",),
        expected_source_commit="a" * 40,
    )


def test_retained_output_inventory_is_complete_when_tree_stays_unchanged(
    tmp_path: Path,
) -> None:
    output = _output_tree(tmp_path)

    inventory = release_preparation_failure.retained_output_inventory(tmp_path, output)

    assert inventory.complete
    assert inventory.stable
    assert tuple(file.path for file in inventory.files) == (
        "build/releases/candidate-failure/native-command.json",
    )
    assert (
        inventory.files[0].sha256
        == hashlib.sha256((output / "native-command.json").read_bytes()).hexdigest()
    )


def test_changed_output_tree_is_recorded_as_unstable_and_incomplete(
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    output = _output_tree(tmp_path)
    original_digest = release_preparation_failure.digest

    def hash_then_add_output(path: Path) -> str:
        result = original_digest(path)
        (output / "late-output.bin").write_bytes(b"appeared during inventory")
        return result

    monkeypatch.setattr(release_preparation_failure, "digest", hash_then_add_output)
    receipt_path = release_preparation_failure.write_preparation_failure_receipt(
        tmp_path,
        _request(),
        ("controller",),
        SourceState(commit="a" * 40, clean=True),
        output,
        ValueError("native check failed"),
    )

    receipt = read_model(receipt_path, ReleasePreparationFailureReceipt)
    assert receipt.schema_version == "3"
    assert receipt.retained_output_inventory_stable is False
    assert receipt.retained_output_inventory_complete is False
    assert tuple(file.path for file in receipt.retained_outputs) == (
        "build/releases/candidate-failure/native-command.json",
    )


def test_failure_inventory_owner_is_focused_and_release_orchestration_delegates() -> None:
    owner = Path(release_preparation_failure.__file__)
    assert len(owner.read_text(encoding="utf-8").splitlines()) < 500
    source = owner.read_text(encoding="utf-8")
    assert "class RetainedOutputInventory" in source
    assert "def retained_output_inventory(" in source
    assert "def write_preparation_failure_receipt(" in source

    preparation = Path(__file__).parents[1] / "kicad_tooling/hwrepo/release_preparation.py"
    assert "from .release_preparation_failure import" in preparation.read_text(encoding="utf-8")
