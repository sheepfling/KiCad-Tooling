"""CLI/MCP parity for release readiness and package lifecycle operations."""

from __future__ import annotations

import pytest
from mcp import Client

from kicad_tooling.hwrepo.evidence import digest, source_state
from kicad_tooling.hwrepo.mcp_server import create_server
from kicad_tooling.hwrepo.models import ReleasePackageReport, ReleaseReadinessReport
from tests.artifact_parity_support import ArtifactParityContext, run_async_test

pytestmark = [pytest.mark.parity_lint, pytest.mark.slow]


@run_async_test
async def test_release_readiness_and_archive_lifecycle_parity(
    artifact_parity: ArtifactParityContext,
) -> None:
    fixture = artifact_parity.fixture
    cli_ready = await artifact_parity.cli(
        "kicad_tooling.release",
        ReleaseReadinessReport,
        "check",
        "--manifest",
        fixture.manifest_name,
    )
    async with Client(
        create_server(artifact_parity.root, allow_exports=True), mode="legacy"
    ) as client:
        mcp_ready = await artifact_parity.call(
            client, "check_release", ReleaseReadinessReport, {"manifest": fixture.manifest_name}
        )
        assert cli_ready == mcp_ready
        assert mcp_ready.status == "PASS"
        assert not mcp_ready.build_authorized
        cli_archive = artifact_parity.root / "build/packages/cli-review.zip"
        mcp_archive = artifact_parity.root / "build/packages/mcp-review.zip"
        cli_package = await artifact_parity.cli(
            "kicad_tooling.release",
            ReleasePackageReport,
            "package",
            "--manifest",
            fixture.manifest_name,
            "--output",
            str(cli_archive),
        )
        mcp_package = await artifact_parity.call(
            client,
            "package_release",
            ReleasePackageReport,
            {"manifest": fixture.manifest_name, "package_id": "mcp-review"},
        )
        assert cli_package.package_sha256 == digest(cli_archive)
        assert mcp_package.package_sha256 == digest(mcp_archive)
        # ZIP container timestamps can differ. Every decompressed member,
        # including Git bundle, source binding and payload digests, must match.
        assert artifact_parity.archive_members(cli_archive) == artifact_parity.archive_members(
            mcp_archive
        )
        assert artifact_parity.archive_metadata(cli_archive) == artifact_parity.archive_metadata(
            mcp_archive
        )
        assert cli_package.model_copy(
            update={"package": "<archive>", "package_sha256": "<zip-container>"}
        ) == mcp_package.model_copy(
            update={"package": "<archive>", "package_sha256": "<zip-container>"}
        )
        for archive in (cli_archive, mcp_archive):
            cli_verified = await artifact_parity.cli(
                "kicad_tooling.release",
                ReleasePackageReport,
                "verify",
                "--archive",
                str(archive),
            )
            mcp_verified = await artifact_parity.call(
                client,
                "verify_package",
                ReleasePackageReport,
                {"archive": archive.relative_to(artifact_parity.root).as_posix()},
            )
            assert cli_verified == mcp_verified
            assert mcp_verified.status == "PASS"
            assert not mcp_verified.build_authorized
        cli_destination = artifact_parity.root / "build/restores/cli-review"
        cli_destination.parent.mkdir(parents=True)
        cli_restored = await artifact_parity.cli(
            "kicad_tooling.release",
            ReleasePackageReport,
            "restore",
            "--archive",
            str(mcp_archive),
            "--destination",
            str(cli_destination),
        )
        mcp_restored = await artifact_parity.call(
            client,
            "restore_package",
            ReleasePackageReport,
            {
                "archive": mcp_archive.relative_to(artifact_parity.root).as_posix(),
                "restore_id": "mcp-review",
            },
        )
        assert cli_restored == mcp_restored
        mcp_destination = artifact_parity.root / "build/restores/mcp-review"
        assert source_state(cli_destination) == fixture.source
        assert source_state(mcp_destination) == fixture.source
        for name, content in artifact_parity.archive_members(mcp_archive).items():
            if name.startswith("payload/"):
                relative = name.removeprefix("payload/")
                assert (cli_destination / relative).read_bytes() == content
                assert (mcp_destination / relative).read_bytes() == content

        changed = artifact_parity.root / fixture.config.required_inputs[0]
        changed.write_bytes(changed.read_bytes() + b"\n")
        cli_stale = await artifact_parity.cli(
            "kicad_tooling.release",
            ReleaseReadinessReport,
            "check",
            "--manifest",
            fixture.manifest_name,
            expected_exit=1,
        )
        mcp_stale = await artifact_parity.call(
            client, "check_release", ReleaseReadinessReport, {"manifest": fixture.manifest_name}
        )
        assert cli_stale == mcp_stale
        assert mcp_stale.status == "FAIL"
        assert mcp_stale.issues
        cli_denied = await artifact_parity.cli_process(
            "kicad_tooling.release",
            "package",
            "--manifest",
            fixture.manifest_name,
            "--output",
            str(artifact_parity.root / "build/packages/cli-stale.zip"),
        )
        mcp_denied = await client.call_tool(
            "package_release",
            {"manifest": fixture.manifest_name, "package_id": "mcp-stale"},
        )
        assert cli_denied.returncode == 2
        assert mcp_denied.is_error
        assert "Release is not ready" in cli_denied.stderr
        assert "Release is not ready" in str(mcp_denied.content)
        assert not (artifact_parity.root / "build/packages/cli-stale.zip").exists()
        assert not (artifact_parity.root / "build/packages/mcp-stale.zip").exists()
