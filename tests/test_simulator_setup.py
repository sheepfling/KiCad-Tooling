"""Hosted setup fails closed before running unverified archive contents."""

from __future__ import annotations

import io
import json
import subprocess
import tarfile
import tempfile
import unittest
from pathlib import Path
from unittest.mock import Mock, patch

from kicad_tooling.ci_hosted_support import HostedLog
from kicad_tooling.hwrepo import simulator_setup as setup
from kicad_tooling.hwrepo.command_evidence_models import CommandEvidence


class SimulatorSetupTests(unittest.TestCase):
    def test_exact_installed_version_needs_no_download_or_build(self) -> None:
        probe = setup.ExactExecutableProbe(
            status=setup.ExactExecutableProbeStatus.MATCHED,
            requested_version="47",
            candidate_path="/approved/ngspice",
            command=CommandEvidence(
                argv=("/approved/ngspice", "--version"),
                started_utc="2026-12-04T00:00:00Z",
                returncode=0,
                stdout="ngspice-47",
            ),
        )
        with (
            patch.object(setup, "probe_exact_executable", return_value=probe),
            patch.object(setup.urllib.request, "urlopen") as download,
        ):
            self.assertEqual(setup.ensure(Path("/unused"), "47", None, Mock()), "/approved/ngspice")
        download.assert_not_called()

    def test_unknown_version_missing_pin_or_unreviewed_version_never_downloads(self) -> None:
        with (
            patch.object(
                setup,
                "probe_exact_executable",
                side_effect=lambda _name, version: setup.ExactExecutableProbe(
                    status=setup.ExactExecutableProbeStatus.NOT_FOUND,
                    requested_version=version,
                    candidate_path=None,
                    command=None,
                ),
            ),
            patch.object(setup.urllib.request, "urlopen") as download,
        ):
            for version in ("UNREVIEWED", "999999", "../47"):
                with self.subTest(version=version), self.assertRaises(ValueError):
                    setup.ensure(Path("/unused"), version, None, Mock())
        download.assert_not_called()

    def test_hash_mismatch_never_extracts_or_executes(self) -> None:
        with tempfile.TemporaryDirectory() as temporary:
            response = io.BytesIO(b"not the approved archive")
            response.url = "https://mirror.example.invalid/ngspice.tar.gz"  # type: ignore[attr-defined]
            log = Mock()
            with (
                patch.object(
                    setup,
                    "probe_exact_executable",
                    return_value=setup.ExactExecutableProbe(
                        status=setup.ExactExecutableProbeStatus.NOT_FOUND,
                        requested_version="47",
                        candidate_path=None,
                        command=None,
                    ),
                ),
                patch.object(setup.shutil, "which", return_value="/compiler"),
                patch.object(setup.urllib.request, "urlopen", return_value=response),
                patch.object(setup, "unpack") as unpack,
                self.assertRaisesRegex(ValueError, "SHA-256 mismatch"),
            ):
                setup.ensure(Path(temporary), "47", "0" * 64, log)
            unpack.assert_not_called()
            log.run.assert_not_called()

    def test_probe_distinguishes_missing_wrong_version_and_command_failure(self) -> None:
        with patch.object(setup.shutil, "which", return_value=None):
            missing = setup.probe_exact_executable("ngspice", "47")
        self.assertEqual(missing.status, setup.ExactExecutableProbeStatus.NOT_FOUND)
        self.assertIsNone(missing.command)

        with (
            patch.object(setup.shutil, "which", return_value="/usr/bin/ngspice"),
            patch.object(
                setup.subprocess,
                "run",
                return_value=subprocess.CompletedProcess(
                    ("ngspice", "--version"), 0, "ngspice-46", ""
                ),
            ),
        ):
            wrong_version = setup.probe_exact_executable("ngspice", "47")
        self.assertEqual(wrong_version.status, setup.ExactExecutableProbeStatus.VERSION_MISMATCH)
        self.assertEqual(wrong_version.command.returncode if wrong_version.command else None, 0)

        with (
            patch.object(setup.shutil, "which", return_value="/usr/bin/ngspice"),
            patch.object(
                setup.subprocess,
                "run",
                return_value=subprocess.CompletedProcess(
                    ("ngspice", "--version"), 9, "", "probe failed"
                ),
            ),
        ):
            failed = setup.probe_exact_executable("ngspice", "47")
        self.assertEqual(failed.status, setup.ExactExecutableProbeStatus.COMMAND_FAILED)
        self.assertEqual(failed.command.returncode if failed.command else None, 9)

    def test_probe_accepts_only_the_requested_reported_version(self) -> None:
        with (
            patch.object(setup.shutil, "which", return_value="/synthetic/ngspice"),
            patch.object(
                setup.subprocess,
                "run",
                return_value=subprocess.CompletedProcess(
                    ("ngspice", "--version"), 0, "ngspice-47", ""
                ),
            ),
        ):
            probe = setup.probe_exact_executable("ngspice", "47")

        self.assertEqual(probe.status, setup.ExactExecutableProbeStatus.MATCHED)
        self.assertEqual(probe.candidate_path, str(Path("/synthetic/ngspice").resolve()))
        self.assertEqual(probe.command.stdout if probe.command else None, "ngspice-47")

    def test_probe_model_rejects_status_payload_disagreement(self) -> None:
        with self.assertRaisesRegex(ValueError, "MATCHED probe"):
            setup.ExactExecutableProbe(
                status=setup.ExactExecutableProbeStatus.MATCHED,
                requested_version="47",
                candidate_path="/synthetic/ngspice",
                command=CommandEvidence(
                    argv=("/synthetic/ngspice", "--version"),
                    started_utc="2026-12-04T00:00:00Z",
                    returncode=1,
                ),
            )

    def test_probe_timeout_retains_partial_command_output(self) -> None:
        timeout = subprocess.TimeoutExpired(
            ("/usr/bin/ngspice", "--version"),
            30,
            output=b"ngspice-",
            stderr=b"version probe stalled",
        )
        with (
            patch.object(setup.shutil, "which", return_value="/usr/bin/ngspice"),
            patch.object(setup.subprocess, "run", side_effect=timeout),
        ):
            probe = setup.probe_exact_executable("ngspice", "47")
        self.assertEqual(probe.status, setup.ExactExecutableProbeStatus.TIMED_OUT)
        self.assertIsNotNone(probe.command)
        assert probe.command is not None
        self.assertEqual(probe.command.returncode, 124)
        self.assertEqual(probe.command.stdout, "ngspice-")
        self.assertEqual(probe.command.stderr, "version probe stalled")

    def test_probe_startup_error_keeps_returncode_127(self) -> None:
        with (
            patch.object(setup.shutil, "which", return_value="/usr/bin/ngspice"),
            patch.object(
                setup.subprocess,
                "run",
                side_effect=OSError("synthetic executable disappeared"),
            ),
        ):
            probe = setup.probe_exact_executable("ngspice", "47")
        self.assertEqual(probe.status, setup.ExactExecutableProbeStatus.STARTUP_FAILED)
        self.assertEqual(probe.command.returncode if probe.command else None, 127)
        self.assertEqual(
            probe.command.error if probe.command else None,
            "synthetic executable disappeared",
        )

    def test_ensure_logs_probe_reason_before_source_build_fallback(self) -> None:
        with tempfile.TemporaryDirectory() as temporary:
            log = Mock()
            timeout = subprocess.TimeoutExpired(
                ("/usr/bin/ngspice", "--version"), 30, output=b"partial probe"
            )

            def which(name: str) -> str | None:
                return "/usr/bin/ngspice" if name == "ngspice" else None

            with (
                patch.object(setup.shutil, "which", side_effect=which),
                patch.object(setup.subprocess, "run", side_effect=timeout),
                self.assertRaisesRegex(ValueError, "Simulator build prerequisites missing"),
            ):
                setup.ensure(Path(temporary), "47", None, log)

            log.event.assert_any_call(
                "simulator-probe",
                "FALLBACK",
                probe_status="TIMED_OUT",
                requested_version="47",
                executable="/usr/bin/ngspice",
            )
            log.command.assert_called_once()
            command = log.command.call_args.args[1]
            self.assertEqual(command.argv, ("/usr/bin/ngspice", "--version"))
            self.assertEqual(command.returncode, 124)
            self.assertEqual(command.stdout, "partial probe")
            self.assertEqual(
                command.error,
                "Simulator version probe timed out after 30 seconds",
            )

    def test_hosted_log_retains_typed_command_evidence_without_echoing_streams(
        self,
    ) -> None:
        with tempfile.TemporaryDirectory() as temporary:
            root = Path(temporary)
            log = HostedLog(root, "simulator")
            evidence = CommandEvidence(
                argv=("ngspice", "--version"),
                started_utc="2026-12-04T00:00:00Z",
                returncode=124,
                stdout="partial output",
                stderr="partial diagnostics",
                error="version probe timed out",
            )
            with patch("kicad_tooling.ci_hosted_support.print") as print_message:
                log.command("simulator-version-probe", evidence)

            entries = [
                json.loads(line)
                for line in (log.directory / "events.jsonl")
                .read_text(encoding="utf-8")
                .splitlines()
            ]
            self.assertEqual(entries[-1]["command_evidence"], evidence.model_dump(mode="json"))
            self.assertEqual(entries[-1]["status"], "CAPTURED")
            self.assertEqual(
                print_message.call_args.args[0],
                "hosted-ci: simulator-version-probe captured returncode=124",
            )

    def test_archive_rejects_escape_links_and_wrong_prefix_before_extracting(self) -> None:
        with tempfile.TemporaryDirectory() as temporary:
            root = Path(temporary)
            for name, kind in (
                ("../escape", tarfile.REGTYPE),
                ("ngspice-47/link", tarfile.SYMTYPE),
                ("other/configure", tarfile.REGTYPE),
            ):
                archive = root / "source.tar.gz"
                with tarfile.open(archive, "w:gz") as bundle:
                    member = tarfile.TarInfo(name)
                    member.type = kind
                    member.linkname = "../../escape"
                    bundle.addfile(member)
                with self.assertRaisesRegex(ValueError, "Unsafe"):
                    setup.unpack(archive, root / "unpacked", "47")
                self.assertFalse((root / "unpacked").exists())


if __name__ == "__main__":
    unittest.main()
