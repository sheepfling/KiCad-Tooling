"""Cross-platform CI bootstrap must use the container's Python ABI."""

from __future__ import annotations

import subprocess
import sys
import tempfile
import unittest
import venv
from importlib.metadata import PackageNotFoundError, distribution
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import patch

from kicad_tooling import package_version
from kicad_tooling.hwrepo.contracts import read_model
from kicad_tooling.hwrepo.native_dependencies import (
    capture_native_runtime_environment,
    require_current_native_runtime_environment,
)
from kicad_tooling.hwrepo.native_dependency_models import (
    NativeDependencyPreparationRequest,
    NativePythonIdentity,
    NativeRuntimeEnvironmentReceipt,
)
from kicad_tooling.hwrepo.native_dependency_wheelhouse import write_native_dependency_replay
from kicad_tooling.native_deps import (
    copy_runtime,
    prepare,
    runtime_metadata,
)
from tests.native_environment_support import native_runtime_environment_receipt
from tests.native_wheelhouse_support import write_native_test_wheel

_CONTAINER_PYTHON_313 = (
    '{"version":"3.13.5","implementation":"cpython",'
    '"soabi":"cpython-313-x86_64-linux-gnu","machine":"x86_64",'
    '"wheel_abi":"cp313"}\n'
)


class NativeDependencyTests(unittest.TestCase):
    def setUp(self) -> None:
        temp = tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.root = Path(temp.name).resolve()
        self.image = "example.invalid/kicad@sha256:" + "a" * 64

    def test_installs_linux_wheels_for_the_observed_container_abi(self) -> None:
        commands: list[tuple[str, ...]] = []

        def execute(argv: tuple[str, ...], **_: object) -> subprocess.CompletedProcess[str]:
            command = tuple(str(argument) for argument in argv)
            commands.append(command)
            if "download" in command:
                wheelhouse = Path(command[command.index("--dest") + 1])
                write_native_test_wheel(wheelhouse, "pydantic", "2.13.5")
                write_native_test_wheel(wheelhouse, "snakemd", "2.4.1")
                return subprocess.CompletedProcess(command, 0)
            if command[0] == "docker" and len(commands) == 1:
                return subprocess.CompletedProcess(command, 0, stdout=_CONTAINER_PYTHON_313)
            if command[0] == "docker":
                return subprocess.CompletedProcess(
                    command,
                    0,
                    stdout="/work/build/deps/lib/python3.13/site-packages\n",
                )
            return subprocess.CompletedProcess(command, 0)

        with (
            patch(
                "kicad_tooling.hwrepo.native_dependencies.subprocess.run",
                side_effect=execute,
            ),
            patch(
                "kicad_tooling.hwrepo.native_dependencies.capture_native_runtime_environment",
                side_effect=lambda _environment, _site_packages, image, _python, replay: (
                    native_runtime_environment_receipt(
                        image,
                        replay,
                    )
                ),
            ) as capture,
        ):
            prepare(self.root, self.image, Path("build/deps"))
        probe, create, download, install = commands
        self.assertIn("linux/amd64", probe)
        self.assertIn("python3", probe)
        self.assertNotIn("pip", probe)
        self.assertIn("manylinux2014_x86_64", download)
        self.assertIn("cp313", download)
        self.assertIn("--only-binary=:all:", download)
        self.assertEqual(download[download.index("--python-version") + 1], "3.13")
        self.assertIn("pydantic==2.13.5", download)
        self.assertIn("snakemd==2.4.1", download)
        self.assertIn("--no-index", install)
        self.assertIn("--require-hashes", install)
        self.assertIn("-r", install)
        self.assertNotIn(".", download)
        self.assertIn("-I", create)
        self.assertNotIn("PYTHONPATH", " ".join(create))
        package = self.root / "build/deps/lib/python3.13/site-packages/kicad_tooling"
        self.assertTrue((package / "__init__.py").is_file())
        self.assertTrue((package / "tool-surfaces.json").is_file())
        self.assertFalse((self.root / "build/deps/tools").exists())
        capture.assert_called_once()
        self.assertTrue(
            (self.root / "build/deps/wheelhouse/pydantic-2.13.5-py3-none-any.whl").is_file()
        )
        self.assertIn(
            "pydantic==2.13.5 --hash=sha256:",
            (self.root / "build/deps/wheelhouse/requirements.txt").read_text(encoding="utf-8"),
        )
        self.assertIn(
            "snakemd==2.4.1 --hash=sha256:",
            (self.root / "build/deps/wheelhouse/requirements.txt").read_text(encoding="utf-8"),
        )
        receipt = read_model(
            self.root / "build/deps/runtime-environment.json",
            NativeRuntimeEnvironmentReceipt,
        )
        self.assertEqual(receipt.schema_version, "2")
        self.assertIsNotNone(receipt.dependency_replay)
        self.assertEqual(receipt.dependency_replay.pip_version, distribution("pip").version)

    def test_runtime_environment_capture_hashes_the_overlay_and_copied_tooling(self) -> None:
        environment = self.root / "build/deps"
        site_packages = environment / "lib/python3.13/site-packages"
        tooling = site_packages / "kicad_tooling"
        tooling.mkdir(parents=True)
        (tooling / "__init__.py").write_text("tooling bytes\n", encoding="utf-8")
        dependency = site_packages / "demo_pkg"
        dependency.mkdir()
        dependency_file = dependency / "__init__.py"
        dependency_file.write_text("dependency bytes\n", encoding="utf-8")
        tooling_metadata = site_packages / "kicad_team_tooling-1.0.0.dist-info"
        tooling_metadata.mkdir()
        (tooling_metadata / "METADATA").write_text(
            "Metadata-Version: 2.1\nName: kicad-team-tooling\nVersion: 1.0.0\n",
            encoding="utf-8",
        )
        dependency_metadata = site_packages / "demo_pkg-2.0.dist-info"
        dependency_metadata.mkdir()
        (dependency_metadata / "METADATA").write_text(
            "Metadata-Version: 2.1\nName: demo_pkg\nVersion: 2.0\n",
            encoding="utf-8",
        )
        environment.mkdir(parents=True, exist_ok=True)
        (environment / "pyvenv.cfg").write_text(
            "home = /usr/bin\ninclude-system-site-packages = true\nversion = 3.13.5\n",
            encoding="utf-8",
        )
        python = NativePythonIdentity(
            version="3.13.5",
            implementation="cpython",
            soabi="cpython-313-x86_64-linux-gnu",
            machine="x86_64",
            wheel_abi="cp313",
        )

        before = capture_native_runtime_environment(
            environment,
            site_packages,
            self.image,
            python,
        )
        dependency_file.write_text("changed dependency bytes\n", encoding="utf-8")
        after = capture_native_runtime_environment(environment, site_packages, self.image, python)

        self.assertEqual(before.site_packages_path, "lib/python3.13/site-packages")
        self.assertEqual(
            tuple(package.name for package in before.packages),
            ("demo-pkg", "kicad-team-tooling"),
        )
        self.assertNotEqual(before.site_packages_sha256, after.site_packages_sha256)
        self.assertEqual(before.tooling_tree_sha256, after.tooling_tree_sha256)
        with self.assertRaisesRegex(ValueError, "changed after its receipt"):
            require_current_native_runtime_environment(environment, before)

    def test_runtime_environment_receipt_rechecks_its_offline_wheelhouse(self) -> None:
        environment = self.root / "build/deps"
        site_packages = environment / "lib/python3.13/site-packages"
        (site_packages / "kicad_tooling").mkdir(parents=True)
        (site_packages / "kicad_tooling/__init__.py").write_text("tooling\n", encoding="utf-8")
        environment.mkdir(parents=True, exist_ok=True)
        (environment / "pyvenv.cfg").write_text(
            "home = /usr/bin\ninclude-system-site-packages = true\nversion = 3.13.5\n",
            encoding="utf-8",
        )
        wheelhouse = environment / "wheelhouse"
        wheelhouse.mkdir()
        write_native_test_wheel(wheelhouse, "pydantic", "2.13.5")
        write_native_test_wheel(wheelhouse, "snakemd", "2.4.1")
        replay = write_native_dependency_replay(wheelhouse, "25.0")
        for name, version in (
            ("kicad-team-tooling", "1.0.0"),
            ("pydantic", "2.13.5"),
            ("snakemd", "2.4.1"),
        ):
            distribution_name = name.replace("-", "_")
            metadata = site_packages / f"{distribution_name}-{version}.dist-info"
            metadata.mkdir()
            (metadata / "METADATA").write_text(
                f"Metadata-Version: 2.1\nName: {name}\nVersion: {version}\n",
                encoding="utf-8",
            )
        python = NativePythonIdentity(
            version="3.13.5",
            implementation="cpython",
            soabi="cpython-313-x86_64-linux-gnu",
            machine="x86_64",
            wheel_abi="cp313",
        )

        receipt = capture_native_runtime_environment(
            environment,
            site_packages,
            self.image,
            python,
            replay,
        )

        self.assertEqual(receipt.schema_version, "2")
        self.assertEqual(receipt.dependency_replay, replay)
        require_current_native_runtime_environment(environment, receipt)
        (wheelhouse / "requirements.txt").write_text("pydantic==2.13.5\n", encoding="utf-8")
        with self.assertRaisesRegex(ValueError, "lock does not match"):
            require_current_native_runtime_environment(environment, receipt)

    def test_runtime_environment_capture_rejects_symlinks_in_the_overlay(self) -> None:
        environment = self.root / "build/deps"
        site_packages = environment / "lib/python3.13/site-packages"
        site_packages.mkdir(parents=True)
        (environment / "pyvenv.cfg").write_text(
            "home = /usr/bin\ninclude-system-site-packages = true\nversion = 3.13.5\n",
            encoding="utf-8",
        )
        outside = self.root / "outside.py"
        outside.write_text("outside\n", encoding="utf-8")
        (site_packages / "linked.py").symlink_to(outside)
        python = NativePythonIdentity(
            version="3.13.5",
            implementation="cpython",
            soabi="cpython-313-x86_64-linux-gnu",
            machine="x86_64",
            wheel_abi="cp313",
        )

        with self.assertRaisesRegex(ValueError, "symlink or special file"):
            capture_native_runtime_environment(environment, site_packages, self.image, python)

    def test_runtime_metadata_prefers_installed_dist_info_to_checkout_egg_info(self) -> None:
        site_packages = self.root / "site-packages"
        source_metadata = site_packages / "kicad_team_tooling.egg-info"
        installed_metadata = site_packages / "kicad_team_tooling-0.1.dist-info"
        source_metadata.mkdir(parents=True)
        installed_metadata.mkdir(parents=True)
        source = SimpleNamespace(
            files=(Path("kicad_team_tooling.egg-info/PKG-INFO"),),
            locate_file=lambda item: site_packages / item,
        )
        installed = SimpleNamespace(
            files=(Path("kicad_team_tooling-0.1.dist-info/METADATA"),),
            locate_file=lambda item: site_packages / item,
        )

        with (
            patch(
                "kicad_tooling.hwrepo.native_dependencies.distributions",
                return_value=(source, installed),
            ),
            patch(
                "kicad_tooling.hwrepo.native_dependencies.distribution",
                side_effect=AssertionError("legacy metadata should not win"),
            ),
        ):
            self.assertEqual(runtime_metadata(), installed_metadata)

    def test_copied_runtime_imports_in_a_standard_environment_without_path_injection(self) -> None:
        environment = self.root / "environment"
        venv.EnvBuilder(with_pip=False).create(environment)
        python = environment / ("Scripts/python.exe" if sys.platform == "win32" else "bin/python")
        probe = subprocess.run(
            (str(python), "-I", "-c", "import sysconfig; print(sysconfig.get_path('purelib'))"),
            capture_output=True,
            text=True,
            check=True,
        )
        copy_runtime(Path(probe.stdout.strip()))
        isolated = subprocess.run(
            (str(python), "-I", "-m", "kicad_tooling", "--version"),
            cwd=self.root,
            capture_output=True,
            text=True,
            check=False,
        )
        self.assertEqual(isolated.returncode, 0, isolated.stderr)
        self.assertEqual(isolated.stdout.strip(), f"kicad-team-tooling {package_version()}")

    def test_missing_package_identity_stops_before_container_or_dependency_download(self) -> None:
        with (
            patch("kicad_tooling.hwrepo.native_dependencies.distributions", return_value=()),
            patch(
                "kicad_tooling.hwrepo.native_dependencies.distribution",
                side_effect=PackageNotFoundError("kicad-team-tooling"),
            ),
            patch("kicad_tooling.hwrepo.native_dependencies.subprocess.run") as run,
            self.assertRaisesRegex(ValueError, "Install kicad-team-tooling"),
        ):
            prepare(self.root, self.image, Path("build/deps"))
        run.assert_not_called()
        self.assertFalse((self.root / "build/deps").exists())

    def test_unsupported_container_python_stops_before_dependency_installation(self) -> None:
        with patch("kicad_tooling.hwrepo.native_dependencies.subprocess.run") as run:
            run.return_value = subprocess.CompletedProcess(
                [],
                0,
                stdout=(
                    '{"version":"3.10.15","implementation":"cpython",'
                    '"soabi":"cpython-310-x86_64-linux-gnu","machine":"x86_64",'
                    '"wheel_abi":"cp310"}\n'
                ),
            )
            with self.assertRaisesRegex(ValueError, "requires CPython 3.11"):
                prepare(self.root, self.image, Path("build/deps"))
        self.assertEqual(run.call_count, 1)
        self.assertFalse((self.root / "build/deps").exists())

    def test_rejects_unknown_runtime_and_never_reuses_output(self) -> None:
        with patch("kicad_tooling.hwrepo.native_dependencies.subprocess.run") as run:
            run.return_value = subprocess.CompletedProcess([], 0, stdout="unexpected\n")
            with self.assertRaisesRegex(ValueError, "Unexpected container Python identity"):
                prepare(self.root, self.image, Path("build/deps"))
            self.assertEqual(run.call_count, 1)
        (self.root / "build/deps").mkdir(parents=True)
        with self.assertRaisesRegex(ValueError, "already exists"):
            prepare(self.root, self.image, Path("build/deps"))
        with self.assertRaisesRegex(ValueError, "ignored build"):
            prepare(self.root, self.image, Path("projects/deps"))

    def test_empty_wheel_resolution_stops_before_installation(self) -> None:
        with patch("kicad_tooling.hwrepo.native_dependencies.subprocess.run") as run:
            run.side_effect = [
                subprocess.CompletedProcess([], 0, stdout=_CONTAINER_PYTHON_313),
                subprocess.CompletedProcess(
                    [], 0, stdout="/work/build/deps/lib/python3.13/site-packages\n"
                ),
                subprocess.CompletedProcess([], 0),
            ]
            with self.assertRaisesRegex(ValueError, "contains no wheels"):
                prepare(self.root, self.image, Path("build/deps"))
        self.assertEqual(run.call_count, 3)
        self.assertFalse((self.root / "build/deps/wheelhouse").exists())

    def test_cli_facade_and_typed_owner_share_the_same_operation(self) -> None:
        request = NativeDependencyPreparationRequest(
            root=self.root,
            image=self.image,
            output=Path("build/deps"),
        )
        with patch(
            "kicad_tooling.native_deps._native_dependencies.prepare_native_dependencies"
        ) as prepare_owner:
            prepare(self.root, self.image, Path("build/deps"))
        prepare_owner.assert_called_once_with(request)


if __name__ == "__main__":
    unittest.main()
