"""3D receipt inspection, export, and retained-artifact failure behavior."""

from __future__ import annotations

import hashlib
import json
from pathlib import Path
from unittest.mock import patch

import pytest

from kicad_tooling.hwrepo.model_inventory import (
    ModelInventoryReport,
    ModelInventorySource,
    inspect_models,
)
from kicad_tooling.hwrepo.models import (
    DEFAULT_THREE_D_VIEWS,
    CommandEvidence,
)
from kicad_tooling.hwrepo.project_models import ProjectConfig
from kicad_tooling.hwrepo.three_d import ThreeDReport, generate
from tests.visualize_test_support import (
    BOARD,
    GLB,
    PNG,
    PROJECT,
    STEP,
    VisualizeTestSupport,
    evidence,
    passing_doctor,
)

pytestmark = pytest.mark.template_checkout


class VisualizeTests(VisualizeTestSupport):
    def test_check_models_is_read_only_and_retains_a_coachable_receipt(self) -> None:
        original = self.board.read_bytes()
        result = self.cli(PROJECT, "--check-models")
        self.assertEqual(result.returncode, 0, result.stderr)
        report = ThreeDReport.model_validate_json(result.stdout)
        self.assertEqual((report.status, report.mode, report.runner), ("PASS", "inspect", "none"))
        self.assertEqual(report.board, BOARD)
        self.assertEqual(report.models.status if report.models else None, "REVIEW")
        self.assertEqual(len(report.models.footprints) if report.models else 0, 3)
        self.assertEqual(
            {finding.code for finding in report.models.findings} if report.models else set(),
            {"MODEL_UNASSIGNED"},
        )
        self.assertTrue(report.next_actions)
        self.assertFalse(report.commands)
        self.assertFalse(report.artifacts_sha256)
        receipt = Path(report.run_directory)
        self.assertTrue(receipt.is_relative_to(self.root / "build"))
        self.assertTrue((receipt / "models.json").is_file())
        self.assertTrue((receipt / "visualization.json").is_file())
        self.assertIn("model-inventory", (receipt / "events.log").read_text(encoding="utf-8"))
        self.assertEqual(json.loads((receipt / "run.json").read_text())["status"], "PASS")
        self.assertEqual(self.board.read_bytes(), original)
        self.assertEqual(
            report.source_sha256[BOARD],
            hashlib.sha256(original).hexdigest(),
        )

    def test_board_drift_during_inventory_blocks_the_source_identity(self) -> None:
        original = self.board.read_bytes()

        def mutating_inventory(
            root: Path, config: ProjectConfig, *, source: ModelInventorySource
        ) -> ModelInventoryReport:
            self.board.write_bytes(original + b"\n")
            return inspect_models(root, config, source=source)

        with (
            patch(
                "kicad_tooling.hwrepo.three_d.inspect_models",
                side_effect=mutating_inventory,
            ),
            patch(
                "kicad_tooling.hwrepo.three_d.doctor",
                side_effect=AssertionError("runner must not start after source drift"),
            ) as doctor,
        ):
            report = generate(
                self.root,
                PROJECT,
                check_models=True,
                output=Path("build/inventory-source-drift"),
            )

        self.assertEqual(report.status, "FAIL")
        self.assertIn("changed between capture and model inventory", report.error or "")
        self.assertFalse(report.source_sha256)
        self.assertIsNotNone(report.models)
        doctor.assert_not_called()

    def test_non_pcb_selection_explains_scope_without_starting_a_runner(self) -> None:
        result = self.cli("passive-signal-reference", "--check-models")
        self.assertEqual(result.returncode, 1, result.stderr)
        report = ThreeDReport.model_validate_json(result.stdout)
        self.assertEqual(report.status, "FAIL")
        self.assertIn("3D views require a PCB", report.error or "")
        self.assertIn("Repair the selected project", report.next_actions[0])
        self.assertEqual(report.runner, "none")
        self.assertFalse(report.commands)
        self.assertTrue((Path(report.run_directory) / "visualization.json").is_file())

    def test_broken_model_blocks_export_before_runner_selection(self) -> None:
        source = self.board.read_text(encoding="utf-8")
        marker = '(footprint "StatusLedTraining:Header_1x02"\n'
        self.assertIn(marker, source)
        self.board.write_text(
            source.replace(
                marker,
                marker + '    (model "${KIPRJMOD}/models/missing.step")\n',
                1,
            ),
            encoding="utf-8",
        )
        with patch(
            "kicad_tooling.hwrepo.three_d.doctor", side_effect=AssertionError("runner started")
        ):
            report = generate(self.root, PROJECT, output=Path("build/broken-model"))
        self.assertEqual(report.status, "FAIL")
        self.assertEqual(report.models.status if report.models else None, "FAIL")
        self.assertIn(
            "MODEL_PATH",
            {finding.code for finding in report.models.findings} if report.models else set(),
        )
        self.assertFalse(report.commands)
        self.assertFalse(report.artifacts_sha256)
        receipt = Path(report.run_directory)
        self.assertTrue((receipt / "models.json").is_file())
        self.assertFalse((receipt / "doctor.json").exists())

    def test_wrong_native_version_and_command_failure_keep_actionable_evidence(self) -> None:
        observed: list[tuple[str, ...]] = []

        def wrong_version(
            _root: Path,
            _output: Path,
            _config: object,
            _selected: str,
            _cli: str,
            args: tuple[str, ...],
            timeout: int = 300,
        ) -> CommandEvidence:
            _ = timeout
            observed.append(args)
            return evidence(args, stdout="9.0.0\n")

        with (
            patch("kicad_tooling.hwrepo.three_d.doctor", return_value=passing_doctor()),
            patch(
                "kicad_tooling.hwrepo.three_d._run_kicad",
                side_effect=wrong_version,
            ),
        ):
            version = generate(
                self.root, PROJECT, runner="local", output=Path("build/wrong-version")
            )
        self.assertEqual(version.status, "FAIL")
        self.assertEqual(observed, [("version",)])
        self.assertIn("Use exact KiCad 10.0.5", version.next_actions[0])
        self.assertTrue((Path(version.run_directory) / "version-command.json").is_file())

        def failed_render(
            _root: Path,
            _output: Path,
            _config: object,
            _selected: str,
            _cli: str,
            args: tuple[str, ...],
            timeout: int = 300,
        ) -> CommandEvidence:
            _ = timeout
            observed.append(args)
            if args == ("version",):
                return evidence(args, stdout="10.0.5\n")
            return evidence(args, stderr="cannot load model", returncode=3)

        observed.clear()
        with (
            patch("kicad_tooling.hwrepo.three_d.doctor", return_value=passing_doctor()),
            patch(
                "kicad_tooling.hwrepo.three_d._run_kicad",
                side_effect=failed_render,
            ),
        ):
            failed = generate(
                self.root, PROJECT, runner="local", output=Path("build/failed-render")
            )
        self.assertEqual(failed.status, "FAIL")
        self.assertEqual(len(observed), 2)
        self.assertIn("top-command.json", failed.next_actions[0])
        self.assertEqual(failed.commands["top"].stderr, "cannot load model")
        self.assertFalse(failed.artifacts_sha256)

    def test_success_exit_with_invalid_image_is_not_a_successful_export(self) -> None:
        def invalid_image(
            _root: Path,
            output: Path,
            _config: object,
            _selected: str,
            _cli: str,
            args: tuple[str, ...],
            timeout: int = 300,
        ) -> CommandEvidence:
            _ = timeout
            if args == ("version",):
                return evidence(args, stdout="10.0.5\n")
            (output / "top.png").write_bytes(b"not a PNG despite KiCad exit zero")
            return evidence(args)

        with (
            patch("kicad_tooling.hwrepo.three_d.doctor", return_value=passing_doctor()),
            patch(
                "kicad_tooling.hwrepo.three_d._run_kicad",
                side_effect=invalid_image,
            ),
        ):
            report = generate(
                self.root, PROJECT, runner="local", output=Path("build/invalid-image")
            )
        self.assertEqual(report.status, "FAIL")
        self.assertEqual(set(report.commands), {"version", "top"})
        self.assertFalse(report.artifacts_sha256)
        self.assertIn("missing or invalid", report.next_actions[0])
        self.assertTrue((Path(report.run_directory) / "top-command.json").is_file())

    def test_successful_exports_are_hashed_and_source_rewrites_invalidate_them(self) -> None:
        payloads = {f"{name}.png": PNG for name in DEFAULT_THREE_D_VIEWS}
        payloads.update({"board.step": STEP, "board.glb": GLB})

        def fake_export(
            _root: Path,
            output: Path,
            _config: object,
            _selected: str,
            _cli: str,
            args: tuple[str, ...],
            timeout: int = 300,
        ) -> CommandEvidence:
            _ = timeout
            if args == ("version",):
                return evidence(args, stdout="10.0.5\n")
            filename = Path(args[args.index("-o") + 1]).name
            (output / filename).write_bytes(payloads[filename])
            return evidence(args)

        original = self.board.read_bytes()
        with (
            patch("kicad_tooling.hwrepo.three_d.doctor", return_value=passing_doctor()),
            patch(
                "kicad_tooling.hwrepo.three_d._run_kicad",
                side_effect=fake_export,
            ),
        ):
            good = generate(self.root, PROJECT, runner="local", output=Path("build/good-export"))
        self.assertEqual(good.status, "PASS", good.next_actions)
        self.assertEqual(good.runner, "local")
        self.assertEqual(
            set(good.artifacts_sha256),
            set(payloads) | {"index.html", "viewer.html", "viewer.js", "viewer-license.txt"},
        )
        gallery = (Path(good.run_directory) / "index.html").read_text(encoding="utf-8")
        self.assertIn('src="top.png"', gallery)
        self.assertIn('href="board.glb"', gallery)
        self.assertIn('href="viewer.html"', gallery)
        self.assertIn("Export status: <strong>PASS</strong>", gallery)
        for filename, payload in payloads.items():
            self.assertEqual(good.artifacts_sha256[filename], hashlib.sha256(payload).hexdigest())
            self.assertEqual((Path(good.run_directory) / filename).read_bytes(), payload)
        self.assertEqual(self.board.read_bytes(), original)

        def mutating_export(
            root: Path,
            output: Path,
            config: object,
            selected: str,
            cli: str,
            args: tuple[str, ...],
            timeout: int = 300,
        ) -> CommandEvidence:
            command = fake_export(root, output, config, selected, cli, args, timeout)
            if args != ("version",) and Path(args[args.index("-o") + 1]).name == "top.png":
                self.board.write_bytes(original + b"\n")
            return command

        with (
            patch("kicad_tooling.hwrepo.three_d.doctor", return_value=passing_doctor()),
            patch(
                "kicad_tooling.hwrepo.three_d._run_kicad",
                side_effect=mutating_export,
            ),
        ):
            changed = generate(
                self.root, PROJECT, runner="local", output=Path("build/source-changed")
            )
        self.assertEqual(changed.status, "FAIL")
        self.assertIn("source changed", changed.error or "")
        self.assertFalse((Path(changed.run_directory) / "index.html").exists())
        self.assertNotEqual(self.board.read_bytes(), original)

    def test_selected_views_render_only_requested_pngs_plus_exchange_geometry(self) -> None:
        payloads = {"back.png": PNG, "angled-90.png": PNG, "board.step": STEP, "board.glb": GLB}

        def fake_export(
            _root: Path,
            output: Path,
            _config: object,
            _selected: str,
            _cli: str,
            args: tuple[str, ...],
            timeout: int = 300,
        ) -> CommandEvidence:
            _ = timeout
            if args == ("version",):
                return evidence(args, stdout="10.0.5\n")
            filename = Path(args[args.index("-o") + 1]).name
            (output / filename).write_bytes(payloads[filename])
            return evidence(args)

        with (
            patch("kicad_tooling.hwrepo.three_d.doctor", return_value=passing_doctor()),
            patch(
                "kicad_tooling.hwrepo.three_d._run_kicad",
                side_effect=fake_export,
            ),
        ):
            report = generate(
                self.root,
                PROJECT,
                runner="local",
                views=("back", "angled-90"),
                output=Path("build/selected-views"),
            )
        self.assertEqual(report.status, "PASS", report.next_actions)
        self.assertEqual(set(report.commands), {"version", "back", "angled-90", "step", "glb"})
        self.assertEqual(
            set(report.artifacts_sha256),
            set(payloads) | {"index.html", "viewer.html", "viewer.js", "viewer-license.txt"},
        )
        gallery = (Path(report.run_directory) / "index.html").read_text(encoding="utf-8")
        self.assertIn('src="back.png"', gallery)
        self.assertNotIn('src="top.png"', gallery)

    def test_changed_retained_view_fails_export_and_is_not_listed_as_valid(self) -> None:
        payloads = {"top.png": PNG, "board.step": STEP, "board.glb": GLB}

        def mutating_export(
            _root: Path,
            output: Path,
            _config: object,
            _selected: str,
            _cli: str,
            args: tuple[str, ...],
            timeout: int = 300,
        ) -> CommandEvidence:
            _ = timeout
            if args == ("version",):
                return evidence(args, stdout="10.0.5\n")
            filename = Path(args[args.index("-o") + 1]).name
            (output / filename).write_bytes(payloads[filename])
            if filename == "board.glb":
                (output / "top.png").write_bytes(PNG + b"changed during export")
            return evidence(args)

        with (
            patch("kicad_tooling.hwrepo.three_d.doctor", return_value=passing_doctor()),
            patch("kicad_tooling.hwrepo.three_d._run_kicad", side_effect=mutating_export),
        ):
            report = generate(
                self.root,
                PROJECT,
                runner="local",
                views=("top",),
                output=Path("build/changed-view"),
            )
        self.assertEqual(report.status, "FAIL")
        self.assertNotIn("top.png", report.artifacts_sha256)
        self.assertIn("top.png", report.next_actions[0])
        self.assertEqual(
            set(report.artifacts_sha256),
            {
                "board.step",
                "board.glb",
                "index.html",
                "viewer.html",
                "viewer.js",
                "viewer-license.txt",
            },
        )
        gallery = (Path(report.run_directory) / "index.html").read_text(encoding="utf-8")
        self.assertIn("Export status: <strong>FAIL</strong>", gallery)
        self.assertIn("Recorded files missing or changed: top.png", gallery)
        self.assertNotIn('src="top.png"', gallery)

    def test_partial_export_gallery_shows_failure_and_only_retained_artifacts(self) -> None:
        def partial_export(
            _root: Path,
            output: Path,
            _config: object,
            _selected: str,
            _cli: str,
            args: tuple[str, ...],
            timeout: int = 300,
        ) -> CommandEvidence:
            _ = timeout
            if args == ("version",):
                return evidence(args, stdout="10.0.5\n")
            filename = Path(args[args.index("-o") + 1]).name
            if filename == "top.png":
                (output / filename).write_bytes(PNG)
                return evidence(args)
            return evidence(args, stderr="render failed", returncode=1)

        with (
            patch("kicad_tooling.hwrepo.three_d.doctor", return_value=passing_doctor()),
            patch("kicad_tooling.hwrepo.three_d._run_kicad", side_effect=partial_export),
        ):
            report = generate(self.root, PROJECT, runner="local", output=Path("build/partial"))
        self.assertEqual(report.status, "FAIL")
        self.assertEqual(set(report.artifacts_sha256), {"top.png", "index.html"})
        gallery = (Path(report.run_directory) / "index.html").read_text(encoding="utf-8")
        self.assertIn("Export status: <strong>FAIL</strong>", gallery)
        self.assertIn('src="top.png"', gallery)
        self.assertNotIn('src="bottom.png"', gallery)
        self.assertNotIn('href="board.glb"', gallery)
