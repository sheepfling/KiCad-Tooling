"""Native dependency replay uses a closed, hash-checked wheelhouse contract."""

from __future__ import annotations

import hashlib
from pathlib import Path
from zipfile import ZIP_DEFLATED, ZipFile

import pytest

from kicad_tooling.hwrepo.native_dependency_wheelhouse import (
    verify_native_dependency_replay,
    write_native_dependency_replay,
)
from tests.native_wheelhouse_support import write_native_test_wheel


def test_wheelhouse_lock_records_exact_wheels_and_target_tags(tmp_path: Path) -> None:
    environment = tmp_path / "policy-deps"
    wheelhouse = environment / "wheelhouse"
    wheelhouse.mkdir(parents=True)
    pydantic = write_native_test_wheel(
        wheelhouse,
        "pydantic",
        "2.13.5",
        "cp313-cp313-manylinux_2_17_x86_64",
    )
    snakemd = write_native_test_wheel(wheelhouse, "snakemd", "2.4.1")

    replay = write_native_dependency_replay(wheelhouse, "25.0")

    assert replay.wheelhouse_relative_path == "wheelhouse"
    assert replay.pip_version == "25.0"
    assert tuple(wheel.name for wheel in replay.wheels) == ("pydantic", "snakemd")
    assert replay.wheels[0].tags == ("cp313-cp313-manylinux_2_17_x86_64",)
    assert replay.wheels[0].sha256 == hashlib.sha256(pydantic.read_bytes()).hexdigest()
    assert replay.wheels[1].sha256 == hashlib.sha256(snakemd.read_bytes()).hexdigest()
    lock = (wheelhouse / "requirements.txt").read_text(encoding="utf-8")
    assert lock.splitlines() == [
        f"pydantic==2.13.5 --hash=sha256:{replay.wheels[0].sha256}",
        f"snakemd==2.4.1 --hash=sha256:{replay.wheels[1].sha256}",
    ]
    assert replay.total_size_bytes == sum(wheel.size_bytes for wheel in replay.wheels) + len(
        lock.encode("utf-8")
    )
    assert verify_native_dependency_replay(environment, replay) == replay


def test_staged_wheelhouse_lock_can_move_to_canonical_receipt_path(tmp_path: Path) -> None:
    environment = tmp_path / "policy-deps"
    staging = environment / ".wheelhouse-staging"
    staging.mkdir(parents=True)
    write_native_test_wheel(staging, "pydantic", "2.13.5")

    replay = write_native_dependency_replay(staging, "25.0")

    assert replay.wheelhouse_relative_path == "wheelhouse"
    staging.rename(environment / replay.wheelhouse_relative_path)
    assert verify_native_dependency_replay(environment, replay) == replay


def test_wheelhouse_recheck_rejects_wheel_lock_and_unregistered_file_drift(
    tmp_path: Path,
) -> None:
    environment = tmp_path / "policy-deps"
    wheelhouse = environment / "wheelhouse"
    wheelhouse.mkdir(parents=True)
    wheel = write_native_test_wheel(wheelhouse, "pydantic", "2.13.5")
    replay = write_native_dependency_replay(wheelhouse, "25.0")

    with ZipFile(wheel, "a", compression=ZIP_DEFLATED) as archive:
        archive.writestr("extra.txt", "changed")
    with pytest.raises(ValueError, match="lock does not match"):
        verify_native_dependency_replay(environment, replay)

    wheel.unlink()
    write_native_test_wheel(wheelhouse, "pydantic", "2.13.5")
    (wheelhouse / "unexpected.txt").write_text("not a wheel", encoding="utf-8")
    with pytest.raises(ValueError, match="unregistered file"):
        verify_native_dependency_replay(environment, replay)


def test_wheelhouse_rejects_multiple_wheels_for_one_distribution(tmp_path: Path) -> None:
    wheelhouse = tmp_path / "wheelhouse"
    wheelhouse.mkdir()
    write_native_test_wheel(wheelhouse, "pydantic", "2.13.5")
    write_native_test_wheel(wheelhouse, "pydantic", "2.13.6")

    with pytest.raises(ValueError, match="multiple wheels for one distribution"):
        write_native_dependency_replay(wheelhouse, "25.0")
