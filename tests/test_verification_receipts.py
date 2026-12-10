"""Typed stage artifact inventories for project verification receipts."""

from __future__ import annotations

import ast
import hashlib
import json
from dataclasses import replace
from pathlib import Path
from unittest.mock import patch
from zipfile import ZIP_DEFLATED, ZipFile

import pytest
from pydantic import ValidationError

from kicad_tooling.hwrepo.contracts import parse_model_text, write_model
from kicad_tooling.hwrepo.evidence import digest
from kicad_tooling.hwrepo.native_dependency_wheelhouse import write_native_dependency_replay
from kicad_tooling.hwrepo.verification_receipts import (
    LegacyVerificationOutputManifest,
    VerificationArtifact,
    VerificationOutputManifest,
    VerificationOutputManifestReadState,
    capture_verification_output_manifest,
    inspect_verification_output_manifest,
    read_verification_output_manifest,
    read_verification_output_manifest_with_digest,
    save_verification_output_manifest,
)
from tests.native_environment_support import native_runtime_environment_receipt
from tests.native_wheelhouse_support import write_native_test_wheel

pytestmark = [pytest.mark.template_checkout, pytest.mark.evidence_lint]


def _receipt_tree(root: Path) -> Path:
    directory = root / "build/verification/run-1"
    directory.mkdir(parents=True)
    (directory / "verification.json").write_text('{"status":"PASS"}\n', encoding="utf-8")
    (directory / "verification.txt").write_text("PASS\n", encoding="utf-8")
    (directory / "run.json").write_text("{}\n", encoding="utf-8")
    (directory / "events.log").write_text("verification complete\n", encoding="utf-8")
    return directory


def test_new_manifest_records_registered_stage_paths_and_ignores_runtime_tree(
    tmp_path: Path,
) -> None:
    root = tmp_path / "checkout"
    root.mkdir()
    directory = _receipt_tree(root)
    (directory / "portable.json").write_text('{"status":"PASS"}\n', encoding="utf-8")
    native = directory / "native/controller"
    native.mkdir(parents=True)
    (native / "summary.json").write_text('{"status":"PASS"}\n', encoding="utf-8")
    electrical = directory / "electrical/results"
    electrical.mkdir(parents=True)
    (electrical / "plot.csv").write_text("time,value\n0,1\n", encoding="utf-8")
    runtime = directory / "policy-deps"
    (runtime / "lib").mkdir(parents=True)
    (runtime / "lib/dependency.py").write_text("runtime bytes\n", encoding="utf-8")
    (runtime / "lib64").symlink_to("lib", target_is_directory=True)
    wheelhouse = runtime / "wheelhouse"
    wheelhouse.mkdir()
    write_native_test_wheel(wheelhouse, "pydantic", "2.13.5")
    write_native_test_wheel(wheelhouse, "snakemd", "2.4.1")
    replay = write_native_dependency_replay(wheelhouse, "25.0")
    environment = native_runtime_environment_receipt(
        "example.invalid/kicad@sha256:" + "f" * 64,
        replay,
    )
    write_model(directory / "runtime-environment.json", environment)
    source_hashes = {"projects/controller/project.json": "a" * 64}

    with patch(
        "kicad_tooling.hwrepo.verification_receipts.checkout_input_hashes",
        return_value=source_hashes,
    ):
        manifest = save_verification_output_manifest(root, directory, source_hashes)

    saved = json.loads((directory / "verification-artifacts.json").read_text(encoding="utf-8"))
    assert saved["schema_version"] == "2"
    artifacts = {artifact["path"]: artifact for artifact in saved["artifacts"]}
    assert set(artifacts) == {
        "electrical/results/plot.csv",
        "events.log",
        "native/controller/summary.json",
        "portable.json",
        "policy-deps/wheelhouse/pydantic-2.13.5-py3-none-any.whl",
        "policy-deps/wheelhouse/requirements.txt",
        "policy-deps/wheelhouse/snakemd-2.4.1-py3-none-any.whl",
        "run.json",
        "runtime-environment.json",
        "verification.txt",
    }
    assert artifacts["policy-deps/wheelhouse/requirements.txt"]["stage"] == "native-runtime"
    assert artifacts["policy-deps/wheelhouse/pydantic-2.13.5-py3-none-any.whl"]["sha256"] == digest(
        wheelhouse / "pydantic-2.13.5-py3-none-any.whl"
    )
    assert "policy-deps/lib/dependency.py" not in artifacts
    assert manifest.artifact_digest("native/controller/summary.json") == digest(
        native / "summary.json"
    )
    loaded = read_verification_output_manifest(directory, digest(directory / "verification.json"))
    assert loaded == manifest

    wheel = wheelhouse / "pydantic-2.13.5-py3-none-any.whl"
    with ZipFile(wheel, "a", compression=ZIP_DEFLATED) as archive:
        archive.writestr("extra.txt", "changed")
    with (
        patch(
            "kicad_tooling.hwrepo.verification_receipts.checkout_input_hashes",
            return_value=source_hashes,
        ),
        pytest.raises(ValueError, match="lock does not match"),
    ):
        save_verification_output_manifest(root, directory, source_hashes)


def test_schema_one_manifest_reads_and_serializes_with_its_original_flat_shape() -> None:
    old_artifacts = {
        "events.log": "1" * 64,
        "run.json": "2" * 64,
        "verification.txt": "3" * 64,
    }
    document = json.dumps(
        {
            "schema_version": "1",
            "report_sha256": "4" * 64,
            "source_stable": True,
            "source_hashes": {"projects/controller/project.json": "5" * 64},
            "artifacts_sha256": old_artifacts,
        }
    )

    manifest = parse_model_text(document, LegacyVerificationOutputManifest)

    assert manifest.schema_version == "1"
    assert dict(manifest.artifacts_sha256) == old_artifacts
    assert manifest.artifact_digest("run.json") == old_artifacts["run.json"]
    serialized = manifest.model_dump(mode="json")
    assert serialized["artifacts_sha256"] == old_artifacts
    assert "artifacts" not in serialized


def test_manifest_capture_keeps_path_parsed_value_bytes_and_digest_together(
    tmp_path: Path,
) -> None:
    root = tmp_path / "checkout"
    root.mkdir()
    directory = _receipt_tree(root)
    source_hashes = {"projects/controller/project.json": "a" * 64}
    with patch(
        "kicad_tooling.hwrepo.verification_receipts.checkout_input_hashes",
        return_value=source_hashes,
    ):
        manifest = save_verification_output_manifest(root, directory, source_hashes)

    report_sha256 = digest(directory / "verification.json")
    manifest_path = directory / "verification-artifacts.json"
    captured = capture_verification_output_manifest(directory, report_sha256)
    inspected = inspect_verification_output_manifest(directory, report_sha256)

    assert captured is not None
    assert inspected.status is VerificationOutputManifestReadState.LOADED
    assert inspected.require_capture() == captured
    assert captured.path == manifest_path
    assert captured.manifest == manifest
    assert captured.content == manifest_path.read_bytes()
    assert captured.sha256 == digest(manifest_path)
    assert read_verification_output_manifest(directory, report_sha256) == manifest
    assert read_verification_output_manifest_with_digest(directory, report_sha256) == (
        manifest,
        captured.sha256,
    )
    with pytest.raises(ValueError, match="digest does not match its bytes"):
        replace(captured, content=captured.content + b"changed")

    manifest_path.write_bytes(captured.content + b"\nchanged after capture\n")
    assert captured.content != manifest_path.read_bytes()
    assert captured.sha256 == hashlib.sha256(captured.content).hexdigest()


def test_manifest_inspection_distinguishes_missing_invalid_and_unavailable_states(
    tmp_path: Path,
) -> None:
    root = tmp_path / "checkout"
    root.mkdir()
    directory = _receipt_tree(root)
    report_sha256 = digest(directory / "verification.json")
    manifest_path = directory / "verification-artifacts.json"

    assert (
        inspect_verification_output_manifest(directory, report_sha256).status
        is VerificationOutputManifestReadState.MISSING
    )

    manifest_path.write_text("{not-json}\n", encoding="utf-8")
    assert (
        inspect_verification_output_manifest(directory, report_sha256).status
        is VerificationOutputManifestReadState.INVALID
    )

    manifest_path.unlink()
    manifest_path.symlink_to(directory / "missing-target.json")
    assert (
        inspect_verification_output_manifest(directory, report_sha256).status
        is VerificationOutputManifestReadState.INVALID
    )

    manifest_path.unlink()
    manifest_path.write_text("{}\n", encoding="utf-8")
    with patch(
        "kicad_tooling.hwrepo.verification_receipts.read_regular_bytes",
        side_effect=PermissionError("denied by fixture"),
    ):
        unavailable = inspect_verification_output_manifest(directory, report_sha256)
    assert unavailable.status is VerificationOutputManifestReadState.UNAVAILABLE
    assert unavailable.detail == "denied by fixture"


@pytest.mark.architecture
def test_verification_consumers_use_the_typed_manifest_reader() -> None:
    root = Path(__file__).parents[1] / "kicad_tooling/hwrepo"
    for name in ("review_overview_verification.py", "verification_history_verification.py"):
        tree = ast.parse((root / name).read_text(encoding="utf-8"))
        imports = {
            alias.name
            for node in ast.walk(tree)
            if isinstance(node, ast.ImportFrom)
            and node.level == 1
            and node.module == "verification_receipts"
            for alias in node.names
        }
        assert "inspect_verification_output_manifest" in imports
        assert "capture_verification_output_manifest" not in imports


@pytest.mark.architecture
def test_manifest_capture_compatibility_adapter_keeps_nullable_and_exception_states(
    tmp_path: Path,
) -> None:
    root = tmp_path / "checkout"
    root.mkdir()
    directory = _receipt_tree(root)
    report_sha256 = digest(directory / "verification.json")

    assert capture_verification_output_manifest(directory, report_sha256) is None
    (directory / "verification-artifacts.json").write_text("{}\n", encoding="utf-8")
    with (
        pytest.raises(OSError, match="fixture unavailable"),
        patch(
            "kicad_tooling.hwrepo.verification_receipts.read_regular_bytes",
            side_effect=PermissionError("fixture unavailable"),
        ),
    ):
        capture_verification_output_manifest(directory, report_sha256)


def test_capture_rejects_unregistered_root_outputs_and_nested_symlinks(tmp_path: Path) -> None:
    root = tmp_path / "checkout"
    root.mkdir()
    directory = _receipt_tree(root)
    (directory / "mystery.json").write_text("{}\n", encoding="utf-8")
    source_hashes = {"projects/controller/project.json": "a" * 64}
    with (
        patch(
            "kicad_tooling.hwrepo.verification_receipts.checkout_input_hashes",
            return_value=source_hashes,
        ),
        pytest.raises(ValueError, match="no registered stage"),
    ):
        save_verification_output_manifest(root, directory, source_hashes)

    (directory / "mystery.json").unlink()
    native = directory / "native"
    native.mkdir()
    target = tmp_path / "outside.json"
    target.write_text("{}\n", encoding="utf-8")
    (native / "linked.json").symlink_to(target)
    with (
        patch(
            "kicad_tooling.hwrepo.verification_receipts.checkout_input_hashes",
            return_value=source_hashes,
        ),
        pytest.raises(ValueError, match="symlink"),
    ):
        save_verification_output_manifest(root, directory, source_hashes)


def test_stage_path_must_match_its_registered_owner() -> None:
    with pytest.raises(ValidationError, match="not registered to its stage"):
        VerificationArtifact(stage="portable", path="native/project/summary.json", sha256="a" * 64)


def test_schema_two_rejects_legacy_stage_rows() -> None:
    with pytest.raises(ValidationError, match="must name a registered stage"):
        VerificationOutputManifest(
            report_sha256="a" * 64,
            source_stable=True,
            source_hashes={"projects/controller/project.json": "b" * 64},
            artifacts=(
                VerificationArtifact(stage="legacy", path="events.log", sha256="c" * 64),
                VerificationArtifact(stage="legacy", path="run.json", sha256="d" * 64),
                VerificationArtifact(
                    stage="legacy",
                    path="verification.txt",
                    sha256="e" * 64,
                ),
            ),
        )
