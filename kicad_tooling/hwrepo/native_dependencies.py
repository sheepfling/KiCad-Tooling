"""Prepare pinned native-tool dependencies using the container's Python ABI."""

from __future__ import annotations

import hashlib
import json
import os
import re
import shutil
import stat
import subprocess
import sys
from importlib.metadata import PackageNotFoundError, distribution, distributions
from pathlib import Path, PurePosixPath

from .contracts import (
    FileFingerprint,
    file_fingerprint,
    parse_model_text,
    read_regular_bytes,
    repo_path,
    write_model,
)
from .native_dependency_models import (
    NativeDependencyPreparationRequest,
    NativeDependencyReplay,
    NativePythonIdentity,
    NativeRuntimeEnvironmentReceipt,
    NativeRuntimePackage,
)
from .native_dependency_wheelhouse import (
    verify_native_dependency_replay,
    write_native_dependency_replay,
)

_NATIVE_DEPENDENCY_REQUIREMENTS = ("pydantic==2.13.5", "snakemd==2.4.1")
_NATIVE_WHEEL_PLATFORM = "manylinux2014_x86_64"


def runtime_metadata() -> Path:
    """Locate the installed identity that package_version reports.

    Editable checkouts can expose both source ``.egg-info`` and installed
    ``.dist-info`` metadata. Prefer ``.dist-info`` so copied runtimes report
    the same immutable version as ``kicad_tooling.package_version``.
    """
    for installed in distributions(name="kicad-team-tooling"):
        entries = installed.files or ()
        metadata = tuple(
            Path(str(installed.locate_file(entry))).parent.resolve()
            for entry in entries
            if entry.name == "METADATA" and entry.parent.name.endswith(".dist-info")
        )
        if metadata:
            if len(metadata) != 1 or not metadata[0].is_dir():
                raise ValueError("Installed kicad-team-tooling distribution metadata is incomplete")
            return metadata[0]

    try:
        installed = distribution("kicad-team-tooling")
    except PackageNotFoundError as exc:
        raise ValueError("Install kicad-team-tooling before preparing its native runtime") from exc
    metadata = tuple(
        Path(str(installed.locate_file(entry))).parent.resolve()
        for entry in installed.files or ()
        if (entry.name == "METADATA" and entry.parent.name.endswith(".dist-info"))
        or (entry.name == "PKG-INFO" and entry.parent.name.endswith(".egg-info"))
    )
    if len(metadata) != 1 or not metadata[0].is_dir():
        raise ValueError("Installed kicad-team-tooling distribution metadata is incomplete")
    return metadata[0]


def copy_runtime(destination: Path, metadata: Path | None = None) -> None:
    """Copy exact executing package bytes, assets/profiles, and installed identity.

    The destination is the native virtual environment's actual site-packages.
    No consuming-project source directory is added to Python's import path.
    """
    metadata = runtime_metadata() if metadata is None else metadata
    shutil.copytree(
        Path(__file__).resolve().parents[1],
        destination / "kicad_tooling",
        ignore=shutil.ignore_patterns("__pycache__", "*.pyc"),
    )
    shutil.copytree(metadata, destination / metadata.name)


_RuntimeTreeEntry = tuple[Path, str, bool, FileFingerprint | None]
_RuntimeTreeRecord = tuple[str, bool, str | None]


def _runtime_tree_entries(root: Path) -> tuple[_RuntimeTreeEntry, ...]:
    """Inventory regular files and directories without following runtime links."""
    root_state = root.lstat()
    if not stat.S_ISDIR(root_state.st_mode):
        raise ValueError(f"Runtime tree root is not a regular directory: {root}")
    entries: list[_RuntimeTreeEntry] = []
    for path in sorted(root.rglob("*"), key=lambda item: item.as_posix()):
        state = path.lstat()
        relative = path.relative_to(root).as_posix()
        if stat.S_ISDIR(state.st_mode):
            entries.append((path, relative, True, None))
        elif stat.S_ISREG(state.st_mode):
            entries.append((path, relative, False, file_fingerprint(state)))
        else:
            raise ValueError(f"Runtime tree contains a symlink or special file: {relative}")
    return tuple(entries)


def _runtime_tree_records(root: Path) -> tuple[_RuntimeTreeRecord, ...]:
    """Hash a stable runtime tree as path/type/content records."""
    before = _runtime_tree_entries(root)
    records: list[_RuntimeTreeRecord] = []
    for path, relative, is_directory, expected in before:
        if is_directory:
            records.append((relative, True, None))
            continue
        captured = read_regular_bytes(path)
        if expected is None or file_fingerprint(captured.stat_result) != expected:
            raise ValueError(f"Runtime file changed during environment capture: {relative}")
        records.append((relative, False, hashlib.sha256(captured.content).hexdigest()))
    after = _runtime_tree_entries(root)
    if before != after:
        raise ValueError("Runtime tree changed during environment capture")
    return tuple(records)


def _runtime_tree_digest(records: tuple[_RuntimeTreeRecord, ...], prefix: str = "") -> str:
    """Digest stable tree records with an explicit scope and unambiguous framing."""
    scope = prefix.rstrip("/")
    selected = tuple(
        (path, is_directory, file_sha256)
        for path, is_directory, file_sha256 in records
        if not scope or path == scope or path.startswith(f"{scope}/")
    )
    if not selected:
        raise ValueError(f"Runtime tree is empty for scope: {scope or '<root>'}")
    checksum = hashlib.sha256(b"kicad-native-runtime-tree-v1\0")
    checksum.update(scope.encode("utf-8") + b"\0")
    for path, is_directory, file_sha256 in selected:
        encoded_path = path.encode("utf-8")
        checksum.update(b"d" if is_directory else b"f")
        checksum.update(len(encoded_path).to_bytes(8, "big"))
        checksum.update(encoded_path)
        if file_sha256 is not None:
            checksum.update(bytes.fromhex(file_sha256))
    return checksum.hexdigest()


def _runtime_packages(site_packages: Path) -> tuple[NativeRuntimePackage, ...]:
    """Read normalized installed distribution names and versions from the overlay."""
    packages: list[NativeRuntimePackage] = []
    for installed in distributions(path=[str(site_packages)]):
        try:
            name = installed.metadata["Name"]
        except KeyError as exc:
            raise ValueError("Native runtime contains a distribution without a name") from exc
        if not name.strip():
            raise ValueError("Native runtime contains a distribution without a name")
        normalized_name = re.sub(r"[-_.]+", "-", name).lower()
        packages.append(NativeRuntimePackage(name=normalized_name, version=installed.version))
    inventory = tuple(sorted(packages, key=lambda package: package.name))
    if len({package.name for package in inventory}) != len(inventory):
        raise ValueError("Native runtime contains duplicate normalized distributions")
    if not any(package.name == "kicad-team-tooling" for package in inventory):
        raise ValueError("Native runtime is missing the copied kicad-team-tooling distribution")
    return inventory


def capture_native_runtime_environment(
    environment_root: Path,
    site_packages: Path,
    image: str,
    python: NativePythonIdentity,
    dependency_replay: NativeDependencyReplay | None = None,
) -> NativeRuntimeEnvironmentReceipt:
    """Capture a compact identity for the image, interpreter, and installed overlay."""
    environment_root = environment_root.absolute()
    site_packages = site_packages.absolute()
    try:
        site_relative = site_packages.relative_to(environment_root)
    except ValueError as exc:
        raise ValueError("Native site-packages must be inside the prepared environment") from exc
    if not site_relative.parts or any(part in {".", ".."} for part in site_relative.parts):
        raise ValueError("Native site-packages path is not a normalized environment-relative path")
    current = environment_root
    for part in site_relative.parts:
        current = current / part
        state = current.lstat()
        if stat.S_ISLNK(state.st_mode):
            raise ValueError("Native site-packages path contains a symlink")
    if not stat.S_ISDIR(current.lstat().st_mode):
        raise ValueError("Native site-packages path is not a directory")

    configuration_path = environment_root / "pyvenv.cfg"
    configuration = read_regular_bytes(configuration_path, maximum=16_384)
    try:
        configuration_lines = tuple(
            line.strip() for line in configuration.content.decode("utf-8").splitlines()
        )
    except UnicodeDecodeError as exc:
        raise ValueError("Native virtual-environment configuration is not UTF-8") from exc
    version_line = next(
        (line for line in configuration_lines if line.startswith("version = ")), None
    )
    inheritance_line = next(
        (
            line
            for line in configuration_lines
            if line.startswith("include-system-site-packages = ")
        ),
        None,
    )
    if version_line != f"version = {python.version}":
        raise ValueError("Native virtual-environment Python version differs from its probe")
    if inheritance_line != "include-system-site-packages = true":
        raise ValueError("Native virtual environment does not inherit the pinned image packages")

    records = _runtime_tree_records(site_packages)
    tooling_root = "kicad_tooling"
    if not any(path == f"{tooling_root}/__init__.py" for path, _, _ in records):
        raise ValueError("Native runtime is missing the copied kicad_tooling package")
    return NativeRuntimeEnvironmentReceipt(
        schema_version="2" if dependency_replay is not None else "1",
        image=image,
        platform="linux/amd64",
        python=python,
        system_site_packages=True,
        venv_configuration_sha256=hashlib.sha256(configuration.content).hexdigest(),
        site_packages_path=site_relative.as_posix(),
        site_packages_file_count=sum(not is_directory for _, is_directory, _ in records),
        site_packages_sha256=_runtime_tree_digest(records),
        packages=_runtime_packages(site_packages),
        tooling_tree_sha256=_runtime_tree_digest(records, tooling_root),
        dependency_replay=dependency_replay,
    )


def require_current_native_runtime_environment(
    environment_root: Path,
    expected: NativeRuntimeEnvironmentReceipt,
) -> None:
    """Reject a prepared Python overlay that no longer matches its captured receipt."""
    site_packages = environment_root.joinpath(*PurePosixPath(expected.site_packages_path).parts)
    observed = capture_native_runtime_environment(
        environment_root,
        site_packages,
        expected.image,
        expected.python,
        expected.dependency_replay,
    )
    if observed != expected:
        raise ValueError(
            "Prepared native runtime environment changed after its receipt was captured"
        )
    if expected.dependency_replay is not None:
        verify_native_dependency_replay(environment_root, expected.dependency_replay)


def prepare_native_dependencies(request: NativeDependencyPreparationRequest) -> None:
    """Resolve wheels for the image ABI and copy this installed runtime."""
    root = request.root.resolve()
    output = request.output
    destination = repo_path(root, output.as_posix())
    if len(output.parts) < 2 or output.parts[0] != "build":
        raise ValueError("Native dependencies belong in an ignored build/ directory")
    if destination.exists():
        raise ValueError(f"Dependency destination already exists: {output}")
    if re.fullmatch(r"[^@\s]+@sha256:[0-9a-f]{64}", request.image) is None:
        raise ValueError("Native image must be digest-pinned")
    metadata = runtime_metadata()
    probe = subprocess.run(
        (
            "docker",
            "run",
            "--rm",
            "--platform",
            "linux/amd64",
            "--entrypoint",
            "python3",
            request.image,
            "-c",
            (
                "import json,platform,sys,sysconfig; v=sys.version_info; "
                "print(json.dumps({'version': f'{v.major}.{v.minor}.{v.micro}', "
                "'implementation': sys.implementation.name, "
                "'soabi': sysconfig.get_config_var('SOABI'), "
                "'machine': platform.machine(), 'wheel_abi': f'cp{v.major}{v.minor}'}))"
            ),
        ),
        check=True,
        capture_output=True,
        text=True,
        timeout=120,
    )
    try:
        python = parse_model_text(probe.stdout, NativePythonIdentity)
    except json.JSONDecodeError as exc:
        raise ValueError(f"Unexpected container Python identity: {probe.stdout.strip()!r}") from exc
    major, minor, _ = python.version.split(".")
    # The image has no pip, but stdlib venv supplies normal interpreter-owned
    # import paths. Inherit only the digest-pinned image's KiCad Python bindings.
    destination.parent.mkdir(parents=True, exist_ok=True)
    user: tuple[str, ...] = ()
    if sys.platform != "win32":
        user = ("--user", f"{os.getuid()}:{os.getgid()}")
    environment_path = PurePosixPath("/work") / output.as_posix()
    create = subprocess.run(
        (
            "docker",
            "run",
            "--rm",
            "--platform",
            "linux/amd64",
            *user,
            "--entrypoint",
            "python3",
            "--mount",
            f"type=bind,source={root},target=/work",
            request.image,
            "-I",
            "-c",
            (
                "import subprocess,sys,venv; "
                "venv.EnvBuilder(with_pip=False, system_site_packages=True).create(sys.argv[1]); "
                "subprocess.run([sys.argv[1] + '/bin/python', '-I', '-c', "
                "\"import sysconfig; print(sysconfig.get_path('purelib'))\"], check=True)"
            ),
            str(environment_path),
        ),
        check=True,
        capture_output=True,
        text=True,
        timeout=120,
    )
    native_site = PurePosixPath(create.stdout.strip())
    if (
        not native_site.is_absolute()
        or ".." in native_site.parts
        or not native_site.is_relative_to(environment_path)
        or native_site == environment_path
    ):
        raise ValueError(
            f"Native environment returned an invalid site-packages path: {native_site}"
        )
    site_packages = destination / native_site.relative_to(environment_path).as_posix()
    wheelhouse_staging = destination / ".wheelhouse-staging"
    wheelhouse = destination / "wheelhouse"
    destination.mkdir(parents=True, exist_ok=True)
    wheelhouse_staging.mkdir()
    receipt_written = False
    try:
        pip_version = distribution("pip").version
        target_arguments = (
            "--platform",
            _NATIVE_WHEEL_PLATFORM,
            "--implementation",
            "cp",
            "--python-version",
            f"{major}.{minor}",
            "--abi",
            python.wheel_abi,
            "--only-binary=:all:",
        )
        pip = (sys.executable, "-I", "-m", "pip", "--disable-pip-version-check")
        subprocess.run(
            (
                *pip,
                "download",
                "--dest",
                str(wheelhouse_staging),
                *target_arguments,
                *_NATIVE_DEPENDENCY_REQUIREMENTS,
            ),
            check=True,
            capture_output=True,
            text=True,
            timeout=300,
        )
        replay = write_native_dependency_replay(wheelhouse_staging, pip_version)
        subprocess.run(
            (
                *pip,
                "install",
                "--no-index",
                "--find-links",
                str(wheelhouse_staging),
                "--require-hashes",
                "--target",
                str(site_packages),
                *target_arguments,
                "-r",
                str(wheelhouse_staging / "requirements.txt"),
            ),
            check=True,
            capture_output=True,
            text=True,
            timeout=300,
        )
        copy_runtime(site_packages, metadata)
        wheelhouse_staging.replace(wheelhouse)
        receipt = capture_native_runtime_environment(
            destination,
            site_packages,
            request.image,
            python,
            replay,
        )
        verify_native_dependency_replay(destination, replay)
        write_model(destination / "runtime-environment.json", receipt)
        receipt_written = True
    finally:
        if not receipt_written:
            shutil.rmtree(wheelhouse_staging, ignore_errors=True)
            shutil.rmtree(wheelhouse, ignore_errors=True)
