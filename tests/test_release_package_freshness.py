"""Package publication requires the manifest and artifact inventory to stay current."""

from __future__ import annotations

from pathlib import Path

import pytest

import kicad_tooling.hwrepo.packaging as packaging_service
from kicad_tooling.hwrepo.release_package_models import ReleasePackageReport
from tests.release_configuration_scope_support import build_variant_package

pytestmark = pytest.mark.evidence_lint


@pytest.mark.parametrize(
    ("changed_input", "expected_message"),
    (
        ("manifest", "Release manifest changed during package capture"),
        ("artifact", "Release artifact inventory changed during package capture"),
    ),
)
def test_package_rejects_inputs_changed_after_staged_restore(
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
    changed_input: str,
    expected_message: str,
) -> None:
    scenario = build_variant_package(tmp_path)
    manifest_name = f"build/releases/{scenario.manifest.release_id}/manifest.json"
    target = scenario.root / manifest_name
    if changed_input == "artifact":
        target = scenario.root / scenario.manifest.artifacts[0].path
    original = target.read_bytes()
    original_restore = packaging_service.restore

    def restore_then_change_input(archive: Path, destination: Path) -> ReleasePackageReport:
        report = original_restore(archive, destination)
        target.write_bytes(original + b"\n")
        return report

    monkeypatch.setattr(packaging_service, "restore", restore_then_change_input)
    output = scenario.root / f"build/packages/changed-{changed_input}.zip"
    try:
        with pytest.raises(ValueError, match=expected_message):
            packaging_service.package(scenario.root, manifest_name, output)
        assert not output.exists()
    finally:
        target.write_bytes(original)
