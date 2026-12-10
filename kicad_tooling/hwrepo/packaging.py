"""Package verified releases and restore source plus evidence in an isolated checkout."""

from __future__ import annotations

import hashlib
import os
import shutil
import stat
import subprocess
import tempfile
import zipfile
from pathlib import Path, PurePosixPath
from typing import BinaryIO

from .artifact_access import read_regular_bytes
from .contracts import (
    file_fingerprint,
    parse_model_text,
    read_model,
    repo_path,
    repo_path_is_within,
    write_model,
)
from .evidence import digest, digest_bytes, git
from .release import check, load_release_repository_capture
from .release_artifact_inputs import (
    capture_release_artifact_inventory,
    require_release_artifact_inventory,
)
from .release_contract_models import ReleaseManifest
from .release_package_models import ReleasePackageIndex, ReleasePackageReport


def _open_release_archive(path: Path) -> tuple[BinaryIO, os.stat_result]:
    """Open one regular archive descriptor for both ZIP parsing and hashing."""
    path_state = path.lstat()
    if not stat.S_ISREG(path_state.st_mode):
        raise ValueError("Select a regular release archive without symlinks")
    descriptor = os.open(
        path, os.O_RDONLY | getattr(os, "O_NOFOLLOW", 0) | getattr(os, "O_NONBLOCK", 0)
    )
    stream = os.fdopen(descriptor, "rb")
    opened_state = os.fstat(stream.fileno())
    if not stat.S_ISREG(opened_state.st_mode) or file_fingerprint(path_state) != file_fingerprint(
        opened_state
    ):
        stream.close()
        raise ValueError("Release package archive changed before reading")
    return stream, opened_state


def _stable_release_archive_digest(
    path: Path, stream: BinaryIO, opened_state: os.stat_result
) -> str:
    """Hash the ZIP descriptor and reject mutation or replacement during restore."""
    try:
        path_state = path.lstat()
    except OSError as exc:
        raise ValueError("Release package archive changed while being read") from exc
    current_state = os.fstat(stream.fileno())
    if (
        not stat.S_ISREG(path_state.st_mode)
        or file_fingerprint(opened_state) != file_fingerprint(current_state)
        or file_fingerprint(current_state) != file_fingerprint(path_state)
    ):
        raise ValueError("Release package archive changed while being read")

    checksum = hashlib.sha256()
    stream.seek(0)
    for chunk in iter(lambda: stream.read(65536), b""):
        checksum.update(chunk)

    final_state = os.fstat(stream.fileno())
    try:
        final_path_state = path.lstat()
    except OSError as exc:
        raise ValueError("Release package archive changed while being read") from exc
    if (
        not stat.S_ISREG(final_state.st_mode)
        or file_fingerprint(opened_state) != file_fingerprint(final_state)
        or file_fingerprint(final_state) != file_fingerprint(final_path_state)
    ):
        raise ValueError("Release package archive changed while being read")
    return checksum.hexdigest()


def _unlink_package_output_if_staged_link(output: Path, staged_archive: Path) -> None:
    """Remove only the output link created here, never a concurrent replacement."""
    try:
        output_state = output.lstat()
        staged_state = staged_archive.lstat()
    except OSError:
        return
    if (
        stat.S_ISREG(output_state.st_mode)
        and stat.S_ISREG(staged_state.st_mode)
        and output_state.st_dev == staged_state.st_dev
        and output_state.st_ino == staged_state.st_ino
    ):
        output.unlink()


def package(root: Path, manifest_name: str, output: Path) -> ReleasePackageReport:
    root = root.resolve()
    manifest_path = repo_path(root, manifest_name)
    manifest_bytes, _ = read_regular_bytes(manifest_path, maximum=16 * 1024 * 1024)
    manifest_sha256 = digest_bytes(manifest_bytes)
    manifest = parse_model_text(manifest_bytes.decode("utf-8"), ReleaseManifest)
    release_capture = load_release_repository_capture(root, manifest)
    result = check(root, manifest, capture=release_capture)
    if result.status != "PASS":
        raise ValueError(f"Release is not ready: {result.issues}")
    configuration_selection = release_capture.project_configuration_selection
    if configuration_selection is None or not configuration_selection.identities:
        raise ValueError("Release package requires selected project configuration identities")
    inventory = capture_release_artifact_inventory(root, manifest)
    require_release_artifact_inventory(inventory)
    release_capture.require_current(root)
    output = output.absolute()
    if output.exists():
        raise ValueError("Refusing to replace an existing release package")
    if output.is_relative_to(root) and not output.is_relative_to(root / "build"):
        raise ValueError("In-repository release packages belong under build/")
    output.parent.mkdir(parents=True, exist_ok=True)
    with tempfile.TemporaryDirectory(prefix="kicad-package-", dir=output.parent) as temporary:
        staging = Path(temporary)
        refs = (
            ("HEAD",)
            if manifest.source_tag is None
            else ("HEAD", f"refs/tags/{manifest.source_tag}")
        )
        git(root, "bundle", "create", str(staging / "source.bundle"), *refs)
        files = {"source.bundle": staging / "source.bundle"}
        retained = set(inventory.files_sha256) | {manifest_name}
        for name in retained:
            # .git is exclusively owned by restore's Git clone, never by payload files.
            if any(part.casefold() == ".git" for part in Path(name).parts):
                raise ValueError("Release payload may not contain .git")
            files[f"payload/{name}"] = repo_path(root, name)
        file_hashes = {"source.bundle": digest(files["source.bundle"])}
        for name in sorted(retained):
            observed_sha256 = (
                manifest_sha256 if name == manifest_name else inventory.files_sha256[name]
            )
            if observed_sha256 is None:
                raise ValueError(f"Release payload file is missing: {name}")
            if (
                name == manifest_name
                and name in inventory.files_sha256
                and inventory.files_sha256[name] != manifest_sha256
            ):
                raise ValueError("Release manifest changed during package capture")
            file_hashes[f"payload/{name}"] = observed_sha256
        index = ReleasePackageIndex(
            schema_version="3",
            source_commit=manifest.source_commit,
            manifest=manifest_name,
            files_sha256=file_hashes,
            project_configuration_identities=configuration_selection.identities,
            source_stable=True,
            artifact_enumeration_complete=inventory.artifact_enumeration_complete,
            evidence_references_match=inventory.evidence_references_match,
            report_artifact_digests_match=inventory.report_artifact_digests_match,
        )
        write_model(staging / "package.json", index)
        temporary_archive = staging / "release.zip"
        with zipfile.ZipFile(temporary_archive, "x", compression=zipfile.ZIP_DEFLATED) as archive:
            archive.write(staging / "package.json", "package.json")
            for name, path in sorted(files.items()):
                archive.write(path, name)
        # A package is not complete until source and evidence can actually be restored.
        staged_restore = restore(temporary_archive, staging / "restore-test")
        # Revalidate after staging so late source changes cannot publish a stale package.
        release_capture.require_current(root)
        try:
            current_manifest_bytes, _ = read_regular_bytes(manifest_path, maximum=16 * 1024 * 1024)
        except (OSError, ValueError) as exc:
            raise ValueError("Release manifest changed during package capture") from exc
        if digest_bytes(current_manifest_bytes) != manifest_sha256:
            raise ValueError("Release manifest changed during package capture")
        current_inventory = capture_release_artifact_inventory(root, manifest)
        require_release_artifact_inventory(current_inventory)
        if not inventory.has_same_snapshot_as(current_inventory):
            raise ValueError("Release artifact inventory changed during package capture")
        try:
            os.link(temporary_archive, output)
        except FileExistsError as exc:
            raise ValueError("Refusing to replace an existing release package") from exc
        try:
            package_sha256 = digest(output)
        except (OSError, ValueError):
            _unlink_package_output_if_staged_link(output, temporary_archive)
            raise
        if package_sha256 != staged_restore.package_sha256:
            _unlink_package_output_if_staged_link(output, temporary_archive)
            raise ValueError("Published package differs from bytes validated by staged restore")
    return ReleasePackageReport(
        status="PASS",
        source_commit=manifest.source_commit,
        package=str(output),
        package_sha256=package_sha256,
        manifest=manifest_name,
        source_stable=True,
        artifact_enumeration_complete=inventory.artifact_enumeration_complete,
        evidence_references_match=inventory.evidence_references_match,
        report_artifact_digests_match=inventory.report_artifact_digests_match,
    )


def restore(archive_path: Path, destination: Path) -> ReleasePackageReport:
    """Validate every member before copying; refuse overwrites and unsafe ZIP paths."""
    destination = destination.absolute()
    if destination.exists() or destination.is_symlink():
        raise ValueError("Restore destination already exists")
    if not destination.parent.is_dir():
        raise ValueError("Restore parent directory does not exist")
    archive_stream, archive_opened_state = _open_release_archive(archive_path)
    with (
        archive_stream,
        tempfile.TemporaryDirectory(prefix="kicad-restore-", dir=destination.parent) as temporary,
    ):
        staging = Path(temporary)
        unpacked = staging / "unpacked"
        unpacked.mkdir()
        with zipfile.ZipFile(archive_stream) as archive:
            members = archive.infolist()
            names = [member.filename for member in members]
            if len({name.casefold() for name in names}) != len(names):
                raise ValueError("Duplicate or case-conflicting ZIP members")
            if len(names) > 100000 or sum(member.file_size for member in members) > 4 * 1024**3:
                raise ValueError("Release archive exceeds supported restore limits")
            for member in members:
                mode = member.external_attr >> 16
                if member.is_dir() or mode & 0o170000 not in {0, 0o100000}:
                    raise ValueError("Only regular files are allowed in release packages")
                path = repo_path(unpacked, member.filename)
                if any(part.casefold() == ".git" for part in Path(member.filename).parts):
                    raise ValueError("Release payload may not contain .git")
                path.parent.mkdir(parents=True, exist_ok=True)
                with path.open("xb") as stream, archive.open(member) as incoming:
                    shutil.copyfileobj(incoming, stream)
        index = read_model(unpacked / "package.json", ReleasePackageIndex)
        if set(names) != set(index.files_sha256) | {"package.json"}:
            raise ValueError("Release archive inventory differs from its index")
        if "source.bundle" not in index.files_sha256 or any(
            name != "source.bundle" and not repo_path_is_within(name, "payload")
            for name in index.files_sha256
        ):
            raise ValueError("Release archive has unexpected members")
        for name, expected in index.files_sha256.items():
            if digest(repo_path(unpacked, name)) != expected:
                raise ValueError(f"Release archive hash differs: {name}")
        checkout = staging / "checkout"
        # Disable machine-specific checkout filters and hooks; this restores data only.
        environment = {**os.environ, "GIT_CONFIG_GLOBAL": os.devnull, "GIT_CONFIG_NOSYSTEM": "1"}
        for command in (
            (
                "git",
                "-c",
                f"core.hooksPath={os.devnull}",
                "clone",
                "--no-checkout",
                "--",
                str(unpacked / "source.bundle"),
                str(checkout),
            ),
            (
                "git",
                "-C",
                str(checkout),
                "-c",
                "core.autocrlf=false",
                "-c",
                f"core.hooksPath={os.devnull}",
                "checkout",
                "--detach",
                index.source_commit,
            ),
        ):
            subprocess.run(
                command, env=environment, text=True, capture_output=True, check=True, timeout=120
            )
        for name in index.files_sha256:
            if repo_path_is_within(name, "payload"):
                relative = PurePosixPath(name).relative_to(PurePosixPath("payload")).as_posix()
                target = repo_path(checkout, relative)
                target.parent.mkdir(parents=True, exist_ok=True)
                incoming = repo_path(unpacked, name)
                if target.exists() and digest(target) != digest(incoming):
                    raise ValueError("Release payload attempts to change restored source")
                shutil.copy2(incoming, target)
        manifest = read_model(repo_path(checkout, index.manifest), ReleaseManifest)
        if manifest.source_commit != index.source_commit:
            raise ValueError("Package and manifest source commits differ")
        release_capture = load_release_repository_capture(checkout, manifest)
        result = check(checkout, manifest, capture=release_capture)
        if result.status != "PASS":
            raise ValueError(f"Restored release verification failed: {result.issues}")
        if index.schema_version in {"2", "3"}:
            configuration_selection = release_capture.project_configuration_selection
            if (
                configuration_selection is None
                or configuration_selection.identities != index.project_configuration_identities
            ):
                raise ValueError("Package and restored project configuration identities differ")
        if index.schema_version == "3":
            inventory = capture_release_artifact_inventory(checkout, manifest)
            require_release_artifact_inventory(inventory)
            if (
                inventory.artifact_enumeration_complete != index.artifact_enumeration_complete
                or inventory.evidence_references_match != index.evidence_references_match
                or inventory.report_artifact_digests_match != index.report_artifact_digests_match
            ):
                raise ValueError("Package artifact inventory claims differ from restored evidence")
        git(checkout, "remote", "remove", "origin")
        archive_sha256 = _stable_release_archive_digest(
            archive_path, archive_stream, archive_opened_state
        )
        os.replace(checkout, destination)
    return ReleasePackageReport(
        status="PASS",
        source_commit=index.source_commit,
        package=str(archive_path),
        package_sha256=archive_sha256,
        manifest=index.manifest,
        restored_to=str(destination),
        source_stable=index.source_stable,
        artifact_enumeration_complete=index.artifact_enumeration_complete,
        evidence_references_match=index.evidence_references_match,
        report_artifact_digests_match=index.report_artifact_digests_match,
    )


def verify(archive_path: Path) -> ReleasePackageReport:
    with tempfile.TemporaryDirectory(prefix="kicad-verify-package-") as temporary:
        report = restore(archive_path, Path(temporary) / "checkout")
    return report.model_copy(update={"restored_to": None})
