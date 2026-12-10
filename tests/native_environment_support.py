"""Typed fixtures for native runtime environment receipt tests."""

from __future__ import annotations

from kicad_tooling.hwrepo.native_dependency_models import (
    NativeDependencyReplay,
    NativePythonIdentity,
    NativeRuntimeEnvironmentReceipt,
    NativeRuntimePackage,
)


def native_runtime_environment_receipt(
    image: str,
    dependency_replay: NativeDependencyReplay | None = None,
) -> NativeRuntimeEnvironmentReceipt:
    """Return a valid, compact container environment receipt for orchestration tests."""
    package_records = {
        "kicad-team-tooling": "1.0.0",
        "pydantic": "2.13.5",
    }
    if dependency_replay is not None:
        package_records = {wheel.name: wheel.version for wheel in dependency_replay.wheels}
        package_records["kicad-team-tooling"] = "1.0.0"
    return NativeRuntimeEnvironmentReceipt(
        schema_version="2" if dependency_replay is not None else "1",
        image=image,
        platform="linux/amd64",
        python=NativePythonIdentity(
            version="3.13.5",
            implementation="cpython",
            soabi="cpython-313-x86_64-linux-gnu",
            machine="x86_64",
            wheel_abi="cp313",
        ),
        system_site_packages=True,
        venv_configuration_sha256="a" * 64,
        site_packages_path="lib/python3.13/site-packages",
        site_packages_file_count=2,
        site_packages_sha256="b" * 64,
        packages=tuple(
            NativeRuntimePackage(name=name, version=version)
            for name, version in sorted(package_records.items())
        ),
        tooling_tree_sha256="c" * 64,
        dependency_replay=dependency_replay,
    )
