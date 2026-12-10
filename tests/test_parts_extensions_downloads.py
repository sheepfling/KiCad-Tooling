"""Actual CLI/protocol parity and authority guards for reviewed parts extensions.

Native evidence and external HTTP replies are synthetic. No supplier submission
or CAD download reaches the network, and none of these fixtures approves hardware.
"""

from __future__ import annotations

from unittest.mock import patch

from mcp import Client

from kicad_tooling.hwrepo.auto_cad_models import AutoCadReport
from kicad_tooling.hwrepo.cad_download import fetch_official_footprint
from kicad_tooling.hwrepo.mcp_server import create_server
from tests import test_cad_download as download_fixture
from tests.parts_extensions_test_support import PartsExtensionsSupport
from tests.test_cad_assets import board

_REVIEW_URL = "https://www.digikey.com/short/abc1234"


class PartsExtensionsDownloadTests(PartsExtensionsSupport):
    async def test_download_permission_and_cache_symlink_boundaries(self) -> None:
        cache = self.root / "build/cad-cache"
        with patch("kicad_tooling.hwrepo.cad_download._download") as transfer:
            with self.assertRaisesRegex(ValueError, "allow-downloads"):
                fetch_official_footprint(
                    cache, "Library:Exact_Name", "10.0.5", allow_downloads=False
                )
            transfer.assert_not_called()
        fixture = download_fixture.CadDownloadTests()
        fixture.urls = []
        with patch("kicad_tooling.hwrepo.cad_download._download", side_effect=fixture.download):
            cached = fetch_official_footprint(cache, "Library:Exact_Name", "10.0.5")
        with patch("kicad_tooling.hwrepo.cad_download._download") as transfer:
            self.assertEqual(
                fetch_official_footprint(
                    cache, "Library:Exact_Name", "10.0.5", allow_downloads=False
                ),
                cached,
            )
            transfer.assert_not_called()
        outside = self.base / "outside"
        outside.mkdir()
        for relative in ("build/cache-link", "linked-build/cache"):
            linked = self.root / relative
            link = linked if relative.startswith("build/") else linked.parent
            link.symlink_to(outside, target_is_directory=True)
            with patch("kicad_tooling.hwrepo.cad_download._download") as transfer:
                with self.assertRaisesRegex(ValueError, "symlink"):
                    fetch_official_footprint(linked, "Library:Exact_Name", "10.0.5")
                transfer.assert_not_called()
            link.unlink()
        self.assertEqual(list(outside.iterdir()), [])
        version_cache = self.root / "build/version-cache"
        version_cache.mkdir()
        (version_cache / "kicad-10.0.5").symlink_to(
            cache / "kicad-10.0.5", target_is_directory=True
        )
        with patch("kicad_tooling.hwrepo.cad_download._download") as transfer:
            with self.assertRaisesRegex(ValueError, "symlink"):
                fetch_official_footprint(
                    version_cache, "Library:Exact_Name", "10.0.5", allow_downloads=False
                )
            transfer.assert_not_called()
        pcb = self.root / "examples/projects/controller/kicad/controller.kicad_pcb"
        pcb.write_text(board().replace("Paired:TwoPin", "MissingTestOnly:Missing"))
        with patch("kicad_tooling.hwrepo.cad_download._download") as transfer:
            async with Client(create_server(self.root, allow_exports=True)) as client:
                report = await self.call(
                    client,
                    "preview_auto_cad",
                    AutoCadReport,
                    project_id="controller",
                    view_id="no-download",
                )
            transfer.assert_not_called()
        self.assertEqual(report.status, "NEEDS_REVIEW")
        self.assertIn("allow-downloads", " ".join(report.issues))
