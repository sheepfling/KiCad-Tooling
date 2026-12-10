"""Checkout source inventories exclude generated local tool state."""

from __future__ import annotations

from pathlib import Path

import pytest

from kicad_tooling.hwrepo.repository import checkout_input_hashes

pytestmark = pytest.mark.evidence_lint


def test_checkout_hashes_ignore_rumdl_cache(tmp_path: Path) -> None:
    root = tmp_path / "checkout"
    root.mkdir()
    source = root / "project.json"
    source.write_text('{"project": "controller"}\n', encoding="utf-8")
    cache = root / ".rumdl_cache" / "0.2.77"
    cache.mkdir(parents=True)
    (cache / "report.json").write_text('{"cached": true}\n', encoding="utf-8")

    hashes = checkout_input_hashes(root)

    assert tuple(hashes) == ("project.json",)
