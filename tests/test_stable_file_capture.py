from __future__ import annotations

from pathlib import Path

from kicad_tooling.hwrepo import artifact_access, contracts
from kicad_tooling.hwrepo.contracts import (
    FileFingerprint,
    StableFileRead,
    file_fingerprint,
    read_regular_bytes,
)


def test_stable_read_names_content_and_final_stat_without_breaking_tuple_use(
    tmp_path: Path,
) -> None:
    source = tmp_path / "source.json"
    content = b'{"schema_version":"1"}'
    source.write_bytes(content)

    captured = read_regular_bytes(source)

    assert isinstance(captured, tuple)
    assert captured == (content, captured.stat_result)
    assert captured.content == content
    assert captured.stat_result.st_size == len(content)
    assert artifact_access.StableFileRead is StableFileRead
    assert StableFileRead.__module__ == contracts.__name__


def test_file_fingerprint_names_mutation_fields_and_preserves_tuple_equality(
    tmp_path: Path,
) -> None:
    source = tmp_path / "source.json"
    source.write_bytes(b"data")
    information = source.stat()

    fingerprint = file_fingerprint(information)

    assert isinstance(fingerprint, tuple)
    assert fingerprint == (
        information.st_dev,
        information.st_ino,
        information.st_size,
        information.st_mtime_ns,
        information.st_ctime_ns,
    )
    assert fingerprint.device == information.st_dev
    assert fingerprint.inode == information.st_ino
    assert fingerprint.size_bytes == information.st_size
    assert fingerprint.mtime_ns == information.st_mtime_ns
    assert fingerprint.ctime_ns == information.st_ctime_ns
    assert artifact_access.FileFingerprint is FileFingerprint
    assert FileFingerprint.__module__ == contracts.__name__
