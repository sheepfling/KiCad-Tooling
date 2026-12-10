"""Release package configuration identities follow the selected project scope."""

from __future__ import annotations

import os
import zipfile
from dataclasses import replace
from pathlib import Path
from typing import BinaryIO

import pytest

import kicad_tooling.hwrepo.packaging as packaging_service
from kicad_tooling.hwrepo.packaging import restore
from kicad_tooling.hwrepo.product import load_repository
from kicad_tooling.hwrepo.release import load_release_repository_capture
from kicad_tooling.hwrepo.release_board_variant_selection import (
    require_release_board_variant_sources_current,
    resolve_release_board_variants,
)
from kicad_tooling.hwrepo.release_contract_models import (
    ReleaseManifest,
    ReleaseStatus,
    ReleaseVariant,
)
from kicad_tooling.hwrepo.release_model_types import ReleaseClass
from kicad_tooling.hwrepo.release_package_models import ReleasePackageIndex, ReleasePackageReport
from tests.release_configuration_scope_support import build_variant_package, rewrite_package
from tests.support import reference_root

pytestmark = pytest.mark.evidence_lint


def test_product_variant_configuration_identities_keep_exact_selected_scope_order() -> None:
    root = reference_root()
    product = load_repository(root).products[0]
    variant = product.variants[0]
    manifest = ReleaseManifest(
        release_id="configuration-scope",
        release_class=ReleaseClass.ENGINEERING_REVIEW,
        status=ReleaseStatus.CANDIDATE,
        source_commit="c" * 40,
        toolchain_id="pending",
        projects=(),
        variants=(
            ReleaseVariant(
                product=product.id,
                product_revision=product.revision,
                variant=variant.id,
                variant_revision=variant.revision,
            ),
        ),
        libraries=(),
        interfaces=(),
        artifacts=(),
    )

    capture = load_release_repository_capture(root, manifest)
    selection = capture.project_configuration_selection
    assert selection is not None
    expected_ids = tuple(sorted(capture.repository.product_project_ids[product.id]))
    assert selection.project_ids == expected_ids
    assert tuple(identity.project_id for identity in selection.identities) == expected_ids
    selected_sources = tuple(selection.project(project_id) for project_id in expected_ids)
    assert all(sources is not None for sources in selected_sources)
    assert selection.identities == tuple(
        sources.identity for sources in selected_sources if sources is not None
    )
    board_variants = resolve_release_board_variants(
        capture.repository,
        manifest.variants,
        selection.project_ids,
    )
    selected_product_source = board_variants.selected_sources[0].product_source
    captured_product_source = capture.repository.product_sources[product.id]
    assert selected_product_source.path == captured_product_source.path
    assert selected_product_source.sha256 == captured_product_source.sha256
    require_release_board_variant_sources_current(root, board_variants)

    package_index = ReleasePackageIndex(
        schema_version="2",
        source_commit=manifest.source_commit,
        manifest="build/releases/configuration-scope/manifest.json",
        files_sha256={"source.bundle": "a" * 64},
        project_configuration_identities=selection.identities,
    )
    round_trip = ReleasePackageIndex.model_validate_json(package_index.model_dump_json())
    assert round_trip.project_configuration_identities == selection.identities
    assert round_trip.project_configuration_identities != tuple(reversed(selection.identities))


def test_multi_project_variant_package_round_trip_binds_scope_and_sources(
    tmp_path: Path,
) -> None:
    scenario = build_variant_package(tmp_path)
    root = scenario.root
    manifest = scenario.manifest
    archive = scenario.archive
    package_index = scenario.package_index

    restore_parent = root / "build/restores"
    restore_parent.mkdir(parents=True, exist_ok=True)
    destination = restore_parent / "variant-replay"
    assert restore(archive, destination).status == "PASS"
    restored_capture = load_release_repository_capture(destination, manifest)
    restored_project_sources = restored_capture.project_configuration_selection
    assert restored_project_sources is not None
    assert restored_project_sources.identities == package_index.project_configuration_identities
    original_capture = load_release_repository_capture(root, manifest)
    original_selection = original_capture.project_configuration_selection
    assert original_selection is not None
    restored_variant = resolve_release_board_variants(
        restored_capture.repository,
        manifest.variants,
        restored_project_sources.project_ids,
    )
    original_variant = resolve_release_board_variants(
        original_capture.repository,
        manifest.variants,
        original_selection.project_ids,
    )
    assert restored_variant.selected_sources == original_variant.selected_sources

    reordered_index = package_index.model_copy(
        update={
            "project_configuration_identities": tuple(
                reversed(package_index.project_configuration_identities)
            )
        }
    )
    reordered_archive = root / "build/packages/variant-replay-reordered.zip"
    rewrite_package(
        archive,
        reordered_archive,
        {"package.json": reordered_index.model_dump_json().encode("utf-8")},
    )
    reordered_destination = restore_parent / "variant-replay-reordered"
    with pytest.raises(ValueError, match="configuration identities differ"):
        restore(reordered_archive, reordered_destination)
    assert not reordered_destination.exists()

    corrupt_archive = root / "build/packages/variant-replay-corrupt-bundle.zip"
    rewrite_package(archive, corrupt_archive, {"source.bundle": b"corrupted source bundle"})
    corrupt_destination = restore_parent / "variant-replay-corrupt-bundle"
    with pytest.raises(ValueError, match="hash differs: source.bundle"):
        restore(corrupt_archive, corrupt_destination)
    assert not corrupt_destination.exists()


def test_package_rejects_report_artifact_digest_mismatch(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    scenario = build_variant_package(tmp_path)
    capture = packaging_service.capture_release_artifact_inventory

    def mismatching_capture(root: Path, manifest: ReleaseManifest):
        return replace(capture(root, manifest), report_artifact_digests_match=False)

    monkeypatch.setattr(
        packaging_service, "capture_release_artifact_inventory", mismatching_capture
    )
    output = scenario.root / "build/packages/rejected.zip"

    with pytest.raises(ValueError, match="Report-declared artifact digests"):
        packaging_service.package(
            scenario.root, "build/releases/variant-replay/manifest.json", output
        )
    assert not output.exists()


def test_package_rejects_staging_archive_change_before_publication(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    scenario = build_variant_package(tmp_path)
    original_restore = packaging_service.restore

    def restore_then_change_archive(archive: Path, destination: Path) -> ReleasePackageReport:
        report = original_restore(archive, destination)
        with archive.open("ab") as stream:
            stream.write(b"changed after staged restore")
        return report

    monkeypatch.setattr(packaging_service, "restore", restore_then_change_archive)
    output = scenario.root / "build/packages/replaced-before-publication.zip"

    with pytest.raises(ValueError, match="differs from bytes validated by staged restore"):
        packaging_service.package(
            scenario.root, "build/releases/variant-replay/manifest.json", output
        )
    assert not output.exists()


def test_restore_rechecks_report_artifact_digest_claims(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    scenario = build_variant_package(tmp_path)
    capture = packaging_service.capture_release_artifact_inventory

    def mismatching_capture(root: Path, manifest: ReleaseManifest):
        return replace(capture(root, manifest), report_artifact_digests_match=False)

    monkeypatch.setattr(
        packaging_service, "capture_release_artifact_inventory", mismatching_capture
    )
    destination = scenario.root / "build/restores/rejected-digest-claim"
    destination.parent.mkdir(parents=True, exist_ok=True)

    with pytest.raises(ValueError, match="Report-declared artifact digests"):
        restore(scenario.archive, destination)
    assert not destination.exists()


@pytest.mark.parametrize("mutation", ("in-place", "path-replacement"))
def test_restore_rejects_archive_mutation_during_zip_read(
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
    mutation: str,
) -> None:
    scenario = build_variant_package(tmp_path)
    original_zipfile = zipfile.ZipFile

    def mutate_archive_after_zip_open(file: BinaryIO) -> zipfile.ZipFile:
        archive = original_zipfile(file)
        if mutation == "in-place":
            with scenario.archive.open("ab") as stream:
                stream.write(b"changed while restore is reading")
        else:
            replacement = scenario.archive.with_name("replacement.zip")
            replacement.write_bytes(scenario.archive.read_bytes())
            os.replace(replacement, scenario.archive)
        return archive

    monkeypatch.setattr(packaging_service.zipfile, "ZipFile", mutate_archive_after_zip_open)
    destination = scenario.root / "build/restores/changed-archive"
    destination.parent.mkdir(parents=True, exist_ok=True)

    with pytest.raises(ValueError, match="archive changed while being read"):
        restore(scenario.archive, destination)
    assert not destination.exists()
