"""Real Git/package lifecycle tests using explicitly synthetic check reports.

The hosted native lane separately prepares and restores a package from real KiCad.
"""

from __future__ import annotations

import zipfile
from pathlib import Path
from typing import Literal
from unittest.mock import patch

from kicad_tooling.hwrepo import native_evidence
from kicad_tooling.hwrepo.evidence import (
    verify_native,
)
from kicad_tooling.hwrepo.models import (
    ProjectConfig,
)
from kicad_tooling.hwrepo.packaging import package, restore
from kicad_tooling.hwrepo.releasing import reference
from kicad_tooling.hwrepo.source_state_models import (
    SourceStateCaptureResult,
    SourceStateCaptureStatus,
)
from tests.release_evidence_test_support import ReleaseEvidenceFixture


class ReleaseEvidenceCaptureTests(ReleaseEvidenceFixture):
    def test_native_evidence_keeps_unavailable_source_capture_distinct_from_change(self) -> None:
        unavailable = SourceStateCaptureResult(
            status=SourceStateCaptureStatus.UNAVAILABLE,
            error_type="OSError",
            detail="permission denied reading repository source",
        )
        saved_reference = reference(self.root, self.native_path)

        with (
            patch.object(native_evidence, "capture_source_state", return_value=unavailable),
            self.assertRaisesRegex(
                ValueError,
                "Native evidence source recheck: unavailable source capture.*permission denied",
            ),
        ):
            verify_native(self.root, saved_reference, self.source, self.project_id)

    def test_native_receipts_and_source_are_rechecked_after_evaluation(self) -> None:
        original_check = native_evidence.check_report
        for target in (
            self.native_path,
            self.native_path.parent / "erc.json",
            self.native_path.parent / "erc.command.json",
            self.root / self.config.required_inputs[0],
        ):
            with self.subTest(target=target):
                original = target.read_bytes()
                saved_reference = reference(self.root, self.native_path)

                def change_after_read(
                    path: Path,
                    kind: Literal["erc", "drc"],
                    config: ProjectConfig | None = None,
                    target_path: Path = target,
                ) -> int:
                    result = original_check(path, kind, config)
                    target_path.write_bytes(target_path.read_bytes() + b" ")
                    return result

                try:
                    failure = self.assertRaisesRegex(
                        ValueError, "(hash differs|changed native artifact|source changed)"
                    )
                    with patch.object(native_evidence, "check_report", change_after_read), failure:
                        verify_native(self.root, saved_reference, self.source, self.project_id)
                finally:
                    target.write_bytes(original)

    def test_tampering_missing_extra_and_unsafe_archive_members_fail(self) -> None:
        archive = self.parent / "good.zip"
        package(self.root, self.manifest_name, archive)
        with zipfile.ZipFile(archive) as incoming:
            originals = {name: incoming.read(name) for name in incoming.namelist()}
        review_name = "payload/build/releases/test/review.txt"
        mutations = (
            {**originals, review_name: b"tampered"},
            {name: content for name, content in originals.items() if name != review_name},
            {**originals, "extra.txt": b"extra"},
            {**originals, "../escape.txt": b"unsafe"},
            {**originals, "payload/.git/config": b"unsafe"},
        )
        for index, files in enumerate(mutations):
            with self.subTest(index=index):
                bad = self.parent / f"bad-{index}.zip"
                with zipfile.ZipFile(bad, "w") as outgoing:
                    for name, content in files.items():
                        outgoing.writestr(name, content)
                destination = self.parent / f"rejected-{index}"
                with self.assertRaises((ValueError, FileNotFoundError)):
                    restore(bad, destination)
                self.assertFalse(destination.exists())
