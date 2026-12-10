"""Stable file identity hashing behavior."""

from __future__ import annotations

import hashlib
from pathlib import Path

import pytest

from kicad_tooling.hwrepo.contracts import digest_regular_file
from kicad_tooling.hwrepo.evidence import digest


def test_digest_matches_sha256_for_a_regular_file(tmp_path: Path) -> None:
    source = tmp_path / "evidence.json"
    content = b'{"status":"PASS"}\n'
    source.write_bytes(content)

    assert digest(source) == hashlib.sha256(content).hexdigest()
    captured = digest_regular_file(source)
    assert captured.sha256 == digest(source)
    assert captured.stat_result.st_size == len(content)


def test_digest_rejects_symlinked_evidence(tmp_path: Path) -> None:
    target = tmp_path / "target.json"
    target.write_text("{}", encoding="utf-8")
    link = tmp_path / "evidence.json"
    link.symlink_to(target)

    with pytest.raises(ValueError, match="regular file"):
        digest(link)


def test_digest_rejects_path_replacement_during_hash(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    source = tmp_path / "evidence.json"
    source.write_bytes(b"original evidence")
    replacement = tmp_path / "replacement.json"
    replacement.write_bytes(b"replacement evidence")
    original_sha256 = hashlib.sha256
    replaced = False

    class ReplacingDigest:
        def __init__(self) -> None:
            self.delegate = original_sha256()

        def update(self, content: bytes) -> None:
            nonlocal replaced
            self.delegate.update(content)
            if not replaced:
                replaced = True
                source.unlink()
                source.write_bytes(replacement.read_bytes())

        def hexdigest(self) -> str:
            return self.delegate.hexdigest()

    monkeypatch.setattr("kicad_tooling.hwrepo.contracts.hashlib.sha256", ReplacingDigest)

    with pytest.raises(ValueError, match="changed while reading|path changed"):
        digest(source)
