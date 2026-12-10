"""Release package CLI and MCP parity for selected project configuration scope."""

from __future__ import annotations

import asyncio
import json
import subprocess
import sys
import zipfile
from pathlib import Path
from unittest.mock import patch

import pytest
from mcp import Client

import kicad_tooling.hwrepo.packaging as packaging_service
import kicad_tooling.release as release_cli
from kicad_tooling.hwrepo.evidence import digest
from kicad_tooling.hwrepo.mcp_server import create_server
from kicad_tooling.hwrepo.release import load_release_repository_capture
from kicad_tooling.hwrepo.release_contract_models import ReleaseManifest
from kicad_tooling.hwrepo.release_package_models import ReleasePackageIndex, ReleasePackageReport
from kicad_tooling.hwrepo.release_report_models import ReleaseReadinessReport
from tests.release_configuration_scope_support import build_variant_package, rewrite_package

pytestmark = [
    pytest.mark.evidence_lint,
    pytest.mark.parity_lint,
    pytest.mark.slow,
    pytest.mark.template_checkout,
]


def _cli_release(root: Path, *arguments: str) -> subprocess.CompletedProcess[str]:
    return subprocess.run(
        (
            sys.executable,
            "-I",
            "-m",
            "kicad_tooling.release",
            "--root",
            str(root),
            *arguments,
            "--format",
            "json",
        ),
        capture_output=True,
        text=True,
        check=False,
        timeout=90,
    )


def _archive_members(archive: Path) -> dict[str, bytes]:
    with zipfile.ZipFile(archive) as package_archive:
        return {name: package_archive.read(name) for name in package_archive.namelist()}


async def _assert_package_surface_parity(
    root: Path, archive: Path, manifest: ReleaseManifest
) -> None:
    with zipfile.ZipFile(archive) as package_archive:
        expected_index = ReleasePackageIndex.model_validate_json(
            package_archive.read("package.json")
        )
    async with Client(create_server(root, allow_exports=True), mode="legacy") as client:
        manifest_name = f"build/releases/{manifest.release_id}/manifest.json"
        cli_checked = _cli_release(root, "check", "--manifest", manifest_name)
        assert cli_checked.returncode == 0, cli_checked.stderr
        cli_check_report = ReleaseReadinessReport.model_validate_json(cli_checked.stdout)
        mcp_checked = await client.call_tool("check_release", {"manifest": manifest_name})
        assert not mcp_checked.is_error, mcp_checked.content
        mcp_check_report = ReleaseReadinessReport.model_validate_json(
            json.dumps(mcp_checked.structured_content)
        )
        assert cli_check_report == mcp_check_report
        assert cli_check_report.status == "PASS"
        assert cli_check_report.schema_version == "2"
        assert cli_check_report.source is not None
        assert cli_check_report.source.commit == manifest.source_commit
        assert cli_check_report.source.clean

        cli_archive = root / "build/packages/cli-variant-replay.zip"
        cli_packaged = _cli_release(
            root,
            "package",
            "--manifest",
            manifest_name,
            "--output",
            str(cli_archive),
        )
        assert cli_packaged.returncode == 0, cli_packaged.stderr
        cli_package_report = ReleasePackageReport.model_validate_json(cli_packaged.stdout)
        mcp_package_result = await client.call_tool(
            "package_release",
            {"manifest": manifest_name, "package_id": "mcp-variant-replay"},
        )
        assert not mcp_package_result.is_error, mcp_package_result.content
        mcp_package_report = ReleasePackageReport.model_validate(
            mcp_package_result.structured_content
        )
        assert cli_package_report.model_copy(
            update={"package": "<package>", "package_sha256": "<container>"}
        ) == mcp_package_report.model_copy(
            update={"package": "<package>", "package_sha256": "<container>"}
        )
        assert cli_package_report.source_stable is True
        assert cli_package_report.artifact_enumeration_complete is True
        assert cli_package_report.evidence_references_match is True
        assert cli_package_report.report_artifact_digests_match is True
        mcp_archive = root / "build/packages/mcp-variant-replay.zip"
        assert cli_package_report.package_sha256 == digest(cli_archive)
        assert mcp_package_report.package_sha256 == digest(mcp_archive)
        assert _archive_members(cli_archive) == _archive_members(mcp_archive)
        with zipfile.ZipFile(cli_archive) as packaged_zip:
            adapter_index = ReleasePackageIndex.model_validate_json(
                packaged_zip.read("package.json")
            )
        assert adapter_index.project_configuration_identities == (
            expected_index.project_configuration_identities
        )
        assert adapter_index.schema_version == "3"
        assert adapter_index.source_stable is True
        assert adapter_index.artifact_enumeration_complete is True
        assert adapter_index.evidence_references_match is True
        assert adapter_index.report_artifact_digests_match is True

        cli_verified = _cli_release(root, "verify", "--archive", str(archive))
        assert cli_verified.returncode == 0, cli_verified.stderr
        cli_verify_report = ReleasePackageReport.model_validate_json(cli_verified.stdout)
        mcp_verified = await client.call_tool(
            "verify_package", {"archive": archive.relative_to(root).as_posix()}
        )
        assert not mcp_verified.is_error, mcp_verified.content
        mcp_verify_report = ReleasePackageReport.model_validate(mcp_verified.structured_content)
        assert cli_verify_report == mcp_verify_report
        assert cli_verify_report.status == "PASS"
        assert cli_verify_report.restored_to is None
        assert cli_verify_report.package_sha256 == digest(archive)
        assert cli_verify_report.source_stable is True
        assert cli_verify_report.artifact_enumeration_complete is True
        assert cli_verify_report.evidence_references_match is True
        assert cli_verify_report.report_artifact_digests_match is True

        restore_parent = root / "build/restores"
        restore_parent.mkdir(parents=True, exist_ok=True)
        cli_destination = restore_parent / "cli-variant-replay"
        cli_restored = _cli_release(
            root,
            "restore",
            "--archive",
            str(archive),
            "--destination",
            str(cli_destination),
        )
        assert cli_restored.returncode == 0, cli_restored.stderr
        cli_restore_report = ReleasePackageReport.model_validate_json(cli_restored.stdout)
        mcp_restored = await client.call_tool(
            "restore_package",
            {"archive": archive.relative_to(root).as_posix(), "restore_id": "mcp-variant-replay"},
        )
        assert not mcp_restored.is_error, mcp_restored.content
        mcp_restore_report = ReleasePackageReport.model_validate(mcp_restored.structured_content)
        assert cli_restore_report.model_copy(update={"restored_to": "<restore>"}) == (
            mcp_restore_report.model_copy(update={"restored_to": "<restore>"})
        )
        assert Path(cli_restore_report.restored_to or "") == cli_destination
        assert cli_restore_report.package_sha256 == digest(archive)
        mcp_destination = restore_parent / "mcp-variant-replay"
        assert Path(mcp_restore_report.restored_to or "") == mcp_destination
        for destination in (cli_destination, mcp_destination):
            restored = load_release_repository_capture(destination, manifest)
            selection = restored.project_configuration_selection
            assert selection is not None
            assert selection.identities == expected_index.project_configuration_identities

        for filename, replacement, failure in (
            (
                "reordered",
                {"package.json": _reordered_index(archive).model_dump_json().encode("utf-8")},
                "configuration identities differ",
            ),
            ("corrupt-bundle", {"source.bundle": b"corrupted source bundle"}, "hash differs"),
        ):
            bad_archive = root / f"build/packages/adapter-{filename}.zip"
            rewrite_package(archive, bad_archive, replacement)
            cli_bad_destination = restore_parent / f"cli-{filename}"
            cli_bad = _cli_release(
                root,
                "restore",
                "--archive",
                str(bad_archive),
                "--destination",
                str(cli_bad_destination),
            )
            assert cli_bad.returncode == 2
            assert failure in cli_bad.stderr
            assert not cli_bad_destination.exists()

            mcp_bad_id = f"mcp-{filename}"
            mcp_bad = await client.call_tool(
                "restore_package",
                {"archive": bad_archive.relative_to(root).as_posix(), "restore_id": mcp_bad_id},
            )
            assert mcp_bad.is_error
            assert failure in str(mcp_bad.content)
            assert not (restore_parent / mcp_bad_id).exists()


def _reordered_index(archive: Path) -> ReleasePackageIndex:
    with zipfile.ZipFile(archive) as package_archive:
        index = ReleasePackageIndex.model_validate_json(package_archive.read("package.json"))
    return index.model_copy(
        update={
            "project_configuration_identities": tuple(
                reversed(index.project_configuration_identities)
            )
        }
    )


@pytest.mark.parity_lint
def test_multi_project_variant_cli_and_mcp_package_routes_match(tmp_path: Path) -> None:
    scenario = build_variant_package(tmp_path)
    asyncio.run(_assert_package_surface_parity(scenario.root, scenario.archive, scenario.manifest))


async def _assert_mcp_package_rejects_stale_product_source(
    root: Path, manifest_name: str, package_id: str
) -> None:
    async with Client(create_server(root, allow_exports=True), mode="legacy") as client:
        result = await client.call_tool(
            "package_release", {"manifest": manifest_name, "package_id": package_id}
        )
    assert result.is_error
    assert "changed during operation" in str(result.content)


def test_stale_product_source_during_package_staging_blocks_cli_and_mcp(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]
) -> None:
    scenario = build_variant_package(tmp_path)
    root = scenario.root
    manifest_name = f"build/releases/{scenario.manifest.release_id}/manifest.json"
    product_id = scenario.manifest.variants[0].product
    source = load_release_repository_capture(root, scenario.manifest).repository.product_sources[
        product_id
    ]
    product_path = root / source.path
    original_product_bytes = product_path.read_bytes()
    capture = load_release_repository_capture(root, scenario.manifest)
    product_index_document = capture.repository.product_index_document
    assert product_index_document is not None
    product_index_path = root / product_index_document.source.path
    original_product_index_bytes = product_index_path.read_bytes()
    try:
        product_index_path.write_bytes(original_product_index_bytes + b"\n")
        with pytest.raises(ValueError, match="Product source .* changed during operation"):
            capture.require_current(root)
    finally:
        product_index_path.write_bytes(original_product_index_bytes)
    staged_restore = packaging_service.restore

    def restore_then_change_product(archive: Path, destination: Path) -> ReleasePackageReport:
        report = staged_restore(archive, destination)
        product_path.write_bytes(original_product_bytes + b"\n")
        return report

    monkeypatch.setattr(packaging_service, "restore", restore_then_change_product)
    cli_archive = root / "build/packages/stale-cli.zip"
    with (
        patch(
            "sys.argv",
            [
                "kicad-tooling-release",
                "package",
                "--root",
                str(root),
                "--manifest",
                manifest_name,
                "--output",
                str(cli_archive),
            ],
        ),
        pytest.raises(SystemExit) as cli_failure,
    ):
        release_cli.main()
    assert cli_failure.value.code == 2
    assert "changed during operation" in capsys.readouterr().err
    assert not cli_archive.exists()

    mcp_archive = root / "build/packages/stale-mcp.zip"
    try:
        product_path.write_bytes(original_product_bytes)
        asyncio.run(
            _assert_mcp_package_rejects_stale_product_source(root, manifest_name, "stale-mcp")
        )
        assert not mcp_archive.exists()
    finally:
        product_path.write_bytes(original_product_bytes)
