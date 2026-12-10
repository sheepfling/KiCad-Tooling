"""Chart exports consume only hashed saved evidence and preserve numeric waveforms."""

from __future__ import annotations

import csv
import json
import shutil
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

import pytest

from kicad_tooling.hwrepo.analysis_state_models import AnalysisNotApplicable, AnalysisPending
from kicad_tooling.hwrepo.contracts import read_model, write_model
from kicad_tooling.hwrepo.electrical import simulation_cases
from kicad_tooling.hwrepo.electrical_chart_interactive import case_traces, render_interactive_chart
from kicad_tooling.hwrepo.electrical_charts import (
    _high_frequency_context,  # pyright: ignore[reportPrivateUsage]
    build_charts,
    build_suite,
)
from kicad_tooling.hwrepo.electrical_report_models import ElectricalCheck
from kicad_tooling.hwrepo.electrical_simulation_models import (
    TransientDelayMeasure,
    TransientThresholdCrossing,
)
from kicad_tooling.hwrepo.evidence import digest
from kicad_tooling.hwrepo.models import (
    ElectricalAnalysisReport,
    ElectricalChartsReport,
    ElectricalChartsSuiteReport,
    ElectricalSuiteReport,
)
from kicad_tooling.hwrepo.waveform_data import WaveformData, WaveformSeries
from tests.electrical_simulation_support import PROJECT, install_fixture
from tests.support import reference_root

pytestmark = [pytest.mark.template_checkout]


class ElectricalChartsTests(unittest.TestCase):
    def setUp(self) -> None:
        temporary = tempfile.TemporaryDirectory(prefix="electrical-charts-")
        self.addCleanup(temporary.cleanup)
        self.root = (Path(temporary.name) / "repository").resolve()
        shutil.copytree(reference_root(), self.root)
        self.contract = install_fixture(self.root)
        self.source = self.root / "build/electrical/controller-saved"
        self.source.mkdir(parents=True)
        write_model(self.source / "requirements.json", self.contract)

    def raw(
        self,
        name: str,
        names: tuple[tuple[str, str], ...],
        points: tuple[tuple[complex, ...], ...],
        *,
        complex_mode: bool = False,
    ) -> None:
        directory = self.source / name
        directory.mkdir(exist_ok=True)
        lines = [
            "Title: saved test waveform",
            f"Flags: {'complex' if complex_mode else 'real'}",
            f"No. Variables: {len(names)}",
            f"No. Points: {len(points)}",
            "Variables:",
        ]
        lines.extend(f"{index}\t{label}\t{unit}" for index, (label, unit) in enumerate(names))
        lines.append("Values:")
        for index, values in enumerate(points):
            lines.append(str(index))
            lines.extend(
                f"{value.real:.17g},{value.imag:.17g}" if complex_mode else f"{value.real:.17g}"
                for value in values
            )
        (directory / "waveforms.raw").write_text("\n".join(lines) + "\n")

    def complete(self) -> ElectricalAnalysisReport:
        self.raw(
            "startup",
            (("time", "time"), ("i(value0)", "current")),
            ((0j, 0j), (0.001 + 0j, 4.9 + 0j), (0.005 + 0j, 0.05 + 0j)),
        )
        self.raw(
            "steady-state",
            (
                ("time", "time"),
                ("i(value0)", "current"),
                ("value1", "power"),
                ("v(value2)", "voltage"),
            ),
            (
                (0j, 0j, 0j, 0j),
                (0.004 + 0j, 0.05 + 0j, 0.25 + 0j, 4.95 + 0j),
                (0.005 + 0j, 0.05 + 0j, 0.25 + 0j, 4.95 + 0j),
            ),
        )
        self.raw(
            "passband",
            (
                ("frequency", "frequency"),
                ("value0", "decibel"),
                ("v(in)", "voltage"),
                ("v(out)", "voltage"),
            ),
            (
                (1000 + 0j, -0.001 + 0j, 1 + 0j, 1 - 0.001j),
                (1000000 + 0j, -0.002 + 0j, 1 + 0j, 1 - 0.002j),
                (1000000000 + 0j, -3 + 0j, 1 + 0j, 0.7 - 0.7j),
            ),
            complex_mode=True,
        )
        self.raw(
            "edges",
            (("time", "time"), ("v(value0)", "voltage")),
            ((0j, 0j), (0.000001 + 0j, 1 + 0j), (0.000003 + 0j, 1 + 0j)),
        )
        artifacts = {
            path.relative_to(self.source).as_posix(): digest(path)
            for path in self.source.rglob("*")
            if path.is_file()
        }
        input_hashes: dict[str, str] = {}
        for case in simulation_cases(self.contract):
            input_hashes.update(case.source_sha256)
            input_hashes.update(case.model_sha256)
        report = ElectricalAnalysisReport(
            project_id=PROJECT,
            status="PASS",
            run_directory=str(self.source),
            input_sha256=input_hashes,
            artifacts_sha256=artifacts,
            checks=(),
        )
        write_model(self.source / "electrical.json", report)
        return report

    def complete_with_delay_vectors(self) -> ElectricalAnalysisReport:
        """Add a synthetic authored delay case and its retained event vectors."""
        report = self.complete()
        high_frequency = self.contract.high_frequency
        case = high_frequency.waveforms[0]
        delay = TransientDelayMeasure(
            id="edge-delay",
            basis="Synthetic edge timing review",
            trigger=TransientThresholdCrossing(
                expression="v(in)", threshold=0.5, unit="V", edge="rise"
            ),
            target=TransientThresholdCrossing(
                expression="v(out)", threshold=0.9, unit="V", edge="rise"
            ),
            minimum_s=1e-7,
            maximum_s=5e-7,
        )
        case = case.model_copy(update={"delay_measures": (delay,)})
        high_frequency = high_frequency.model_copy(update={"waveforms": (case,)})
        self.contract = self.contract.model_copy(update={"high_frequency": high_frequency})
        write_model(self.source / "requirements.json", self.contract)
        self.raw(
            "edges",
            (
                ("time", "time"),
                ("v(value0)", "voltage"),
                ("delay_trigger0", "voltage"),
                ("delay_target0", "voltage"),
            ),
            (
                (0j, 0j, 0j, 0j),
                (1e-6 + 0j, 1 + 0j, 1 + 0j, 0.2 + 0j),
                (2e-6 + 0j, 0.8 + 0j, 1 + 0j, 1 + 0j),
                (3e-6 + 0j, 1 + 0j, 1 + 0j, 1 + 0j),
            ),
        )
        artifacts = {
            path.relative_to(self.source).as_posix(): digest(path)
            for path in self.source.rglob("*")
            if path.is_file() and path.name != "electrical.json"
        }
        report = report.model_copy(
            update={
                "artifacts_sha256": artifacts,
                "checks": (
                    ElectricalCheck(
                        id="edges/edge-delay",
                        status="PASS",
                        observed=2e-6,
                        unit="s",
                        detail="Synthetic saved threshold-to-threshold delay.",
                    ),
                ),
            }
        )
        write_model(self.source / "electrical.json", report)
        return report

    def test_unresolved_high_frequency_state_has_no_chart_context(self) -> None:
        for state in (
            AnalysisPending(reason="Review the high-frequency analysis."),
            AnalysisNotApplicable(
                mode="not_applicable", reason="The project has no high-frequency analysis."
            ),
        ):
            contract = self.contract.model_copy(update={"high_frequency": state})
            self.assertEqual(_high_frequency_context(contract, "edges"), ())

    def test_exports_all_cases_and_full_precision_complex_csv(self) -> None:
        self.complete()
        before = (self.source / "electrical.json").read_bytes()
        result = build_charts(self.root, self.source)
        self.assertEqual(result.status, "PASS")
        self.assertEqual(
            {item.id for item in result.cases}, {"startup", "steady-state", "passband", "edges"}
        )
        self.assertTrue(all(item.status == "PASS" for item in result.cases))
        output = Path(result.run_directory)
        self.assertTrue(output.is_relative_to(self.root / "build"))
        self.assertEqual(read_model(output / "charts.json", ElectricalChartsReport), result)
        edges_page = (output / "edges.html").read_text(encoding="utf-8")
        waveform_case = self.contract.high_frequency.waveforms[0]
        self.assertIn("SYNTHETIC EXAMPLE ONLY", edges_page)
        self.assertIn(waveform_case.basis, edges_page)
        self.assertIn("Synthetic 1 MHz source", edges_page)
        self.assertIn("High-frequency basis", edges_page)
        self.assertIn(self.contract.high_frequency.basis, edges_page)
        self.assertIn("Authored reference frequency (Hz)", edges_page)
        self.assertIn(str(self.contract.high_frequency.frequency_hz), edges_page)
        self.assertIn("Authored rise time (s)", edges_page)
        self.assertIn(str(self.contract.high_frequency.rise_time_s), edges_page)
        self.assertIn("Design source state at chart export", edges_page)
        self.assertIn("Model input state at chart export", edges_page)
        self.assertIn("CURRENT", edges_page)
        self.assertNotIn("Authored reference frequency (Hz)", (output / "startup.html").read_text())
        self.assertIn("gain · db(v(out)/v(in))", (output / "passband.html").read_text())
        for label, bindings in (
            ("Bound design source SHA-256", waveform_case.source_sha256),
            ("Bound model input SHA-256", waveform_case.model_sha256),
        ):
            self.assertIn(label, edges_page)
            for path, sha256 in bindings.items():
                self.assertIn(path, edges_page)
                self.assertIn(sha256, edges_page)
        for case in result.cases:
            assert case.csv and case.png and case.svg
            self.assertTrue((output / case.png).stat().st_size > 1000)
            self.assertTrue((output / case.svg).stat().st_size > 1000)
            self.assertEqual(result.artifacts_sha256[case.csv], digest(output / case.csv))
        with (output / "passband.csv").open(newline="") as stream:
            rows = list(csv.reader(stream))
        self.assertIn("v(out).real [voltage]", rows[0])
        self.assertIn("v(out).imag [voltage]", rows[0])
        self.assertEqual(float(rows[1][0]), 1000)
        self.assertEqual(float(rows[1][-1]), -0.001)
        self.assertTrue((output / "grounding.csv").is_file())
        self.assertTrue((output / "power.csv").is_file())
        self.assertEqual((self.source / "electrical.json").read_bytes(), before)

    def test_interactive_page_reports_changed_and_missing_case_inputs(self) -> None:
        self.complete()
        case = self.contract.high_frequency.waveforms[0]
        missing_source = next(iter(case.source_sha256))
        changed_model = next(iter(case.model_sha256))
        (self.root / missing_source).unlink()
        model_path = self.root / changed_model
        model_path.write_bytes(model_path.read_bytes() + b"\n* changed after simulation\n")

        result = build_charts(self.root, self.source)

        page = (Path(result.run_directory) / "edges.html").read_text(encoding="utf-8")
        self.assertIn(f"{missing_source}: MISSING", page)
        self.assertIn(
            f"{changed_model}: CHANGED (observed SHA-256 {digest(model_path)})",
            page,
        )

    def test_interactive_page_keeps_unrecorded_input_inventory_unavailable(self) -> None:
        report = self.complete()
        write_model(self.source / "electrical.json", report.model_copy(update={"input_sha256": {}}))

        result = build_charts(self.root, self.source)

        page = (Path(result.run_directory) / "edges.html").read_text(encoding="utf-8")
        case = self.contract.high_frequency.waveforms[0]
        for path in (next(iter(case.source_sha256)), next(iter(case.model_sha256))):
            self.assertIn(
                f"{path}: UNAVAILABLE (missing or inconsistent analysis input binding)", page
            )

    def test_interactive_page_shows_saved_and_missing_case_checks(self) -> None:
        report = self.complete()
        saved = report.model_copy(
            update={
                "checks": (
                    ElectricalCheck(
                        id="steady-state/average-current",
                        status="FAIL",
                        observed=0.052,
                        unit="A",
                        detail="avg result < project upper limit",
                    ),
                    ElectricalCheck(
                        id="steady-state/average-current/coverage",
                        status="PASS",
                        detail="Measured window covered by waveform samples.",
                    ),
                )
            }
        )
        write_model(self.source / "electrical.json", saved)
        result = build_charts(self.root, self.source)
        page = (Path(result.run_directory) / "steady-state.html").read_text()
        self.assertIn('data-check-id="steady-state/average-current"', page)
        self.assertIn('data-check-status="FAIL"', page)
        self.assertIn("<td>0.052</td><td>A</td>", page)
        self.assertIn("avg result &lt; project upper limit", page)
        self.assertIn('data-check-id="steady-state/average-current/coverage"', page)
        self.assertIn('data-check-status="PASS"', page)
        self.assertIn('data-check-id="steady-state/average-power"', page)
        self.assertIn('data-check-id="steady-state/average-power/coverage"', page)
        self.assertIn('data-check-status="NOT_RECORDED"', page)
        self.assertIn("No matching check is present in the saved analysis receipt.", page)

    def test_interactive_page_plots_authored_delay_vectors_and_thresholds(self) -> None:
        case = self.contract.high_frequency.waveforms[0].model_copy(
            update={
                "delay_measures": (
                    TransientDelayMeasure(
                        id="edge-delay",
                        basis="Synthetic edge timing review",
                        trigger=TransientThresholdCrossing(
                            expression="v(in)", threshold=0.5, unit="V", edge="rise"
                        ),
                        target=TransientThresholdCrossing(
                            expression="v(out)", threshold=0.9, unit="V", edge="rise"
                        ),
                        minimum_s=1e-7,
                        maximum_s=5e-7,
                    ),
                )
            }
        )
        data = WaveformData(
            axis_name="time",
            axis=(0.0, 1e-6, 2e-6, 3e-6),
            series=(
                WaveformSeries("value0", "voltage", (0j, 0.2 + 0j, 0.8 + 0j, 1 + 0j)),
                WaveformSeries("delay_trigger0", "voltage", (0j, 1 + 0j, 1 + 0j, 1 + 0j)),
                WaveformSeries("delay_target0", "voltage", (0j, 0.2 + 0j, 1 + 0j, 1 + 0j)),
            ),
        )

        traces = case_traces(data, case)
        self.assertEqual(
            tuple(trace.id for trace in traces),
            ("overshoot", "edge-delay:trigger", "edge-delay:target"),
        )
        self.assertEqual(traces[0].label, f"overshoot · {case.measures[0].expression}")
        self.assertIn(case.delay_measures[0].trigger.expression, traces[1].label)
        self.assertIn(case.delay_measures[0].target.expression, traces[2].label)
        self.assertEqual(traces[1].y, (0.0, 1.0, 1.0, 1.0))
        self.assertEqual(traces[1].threshold_guides[0].value, 0.5)
        self.assertEqual(traces[1].threshold_guides[0].edge, "rise")
        self.assertEqual(traces[1].threshold_guides[0].occurrence, 1)
        self.assertEqual(traces[1].threshold_guides[0].start, 0.0)
        self.assertEqual(traces[1].threshold_guides[0].stop, case.stop_s)
        page = render_interactive_chart("Edge timing", "time", traces, (), ())
        payload = json.loads(
            page.split('<script type="application/json" id="plot-data">', 1)[1].split(
                "</script>", 1
            )[0]
        )
        self.assertEqual(payload["traces"][1]["threshold_guides"][0]["role"], "trigger")
        self.assertEqual(payload["traces"][1]["threshold_guides"][0]["edge"], "rise")
        self.assertIn("does not locate the event time", page)

    def test_changed_or_unrecorded_waveform_cannot_be_plotted(self) -> None:
        self.complete()
        raw = self.source / "startup/waveforms.raw"
        raw.write_text(raw.read_text().replace("4.9000000000000004", "9.9000000000000004"))
        if "9.9000000000000004" not in raw.read_text():
            raw.write_text(raw.read_text() + "\n")
        with patch("kicad_tooling.hwrepo.electrical_charts.render_case") as renderer:
            result = build_charts(self.root, self.source)
        self.assertEqual(result.status, "FAIL")
        startup = next(item for item in result.cases if item.id == "startup")
        self.assertEqual(startup.status, "FAIL")
        self.assertIn("changed", startup.detail)
        # The tampered case never reaches the renderer.
        self.assertEqual(renderer.call_count, 3)
        self.assertIsNone(startup.png)

    def test_missing_waveform_is_partial_and_suites_are_accepted(self) -> None:
        report = self.complete()
        (self.source / "edges/waveforms.raw").unlink()
        result = build_charts(self.root, self.source)
        self.assertEqual(result.status, "FAIL")  # Recorded but missing is tampering.
        (self.source / "edges/waveforms.raw").write_text("partial data")
        artifacts = dict(report.artifacts_sha256)
        artifacts.pop("edges/waveforms.raw")
        write_model(
            self.source / "electrical.json",
            report.model_copy(update={"artifacts_sha256": artifacts, "status": "FAIL"}),
        )
        (self.source / "edges/waveforms.raw").unlink()
        partial = build_charts(self.root, self.source)
        self.assertEqual(partial.status, "PARTIAL")
        suite = ElectricalSuiteReport(
            status="FAIL",
            projects=(read_model(self.source / "electrical.json", ElectricalAnalysisReport),),
        )
        suite_path = self.root / "build/electrical-suite.json"
        write_model(suite_path, suite)
        batch = build_suite(self.root, suite_path)
        self.assertEqual(batch.status, "PARTIAL")
        self.assertEqual(
            read_model(Path(batch.run_directory) / "suite.json", ElectricalChartsSuiteReport), batch
        )

    def test_source_mutation_during_render_rejects_output_report(self) -> None:
        self.complete()
        from kicad_tooling.hwrepo.electrical_plot import render_case

        raw = self.source / "startup/waveforms.raw"

        def change_after_render(data, case, png, svg) -> None:
            render_case(data, case, png, svg)
            if case.id == "startup":
                raw.write_text(raw.read_text() + "\n")

        with (
            patch(
                "kicad_tooling.hwrepo.electrical_charts.render_case",
                side_effect=change_after_render,
            ),
            self.assertRaisesRegex(ValueError, "changed or is missing"),
        ):
            build_charts(self.root, self.source)

    def test_cli_exports_existing_receipt_as_machine_json(self) -> None:
        self.complete()
        command = subprocess.run(
            (
                sys.executable,
                "-I",
                "-B",
                "-m",
                "kicad_tooling.electrical_charts",
                "--root",
                str(self.root),
                "--receipt",
                "build/electrical/controller-saved",
                "--format",
                "json",
            ),
            text=True,
            capture_output=True,
            check=False,
        )
        self.assertEqual(command.returncode, 0, command.stderr)
        self.assertEqual(json.loads(command.stdout)["status"], "PASS")

    def test_suite_rejects_a_changed_analysis_report(self) -> None:
        report = self.complete()
        suite_path = self.root / "build/electrical-suite.json"
        write_model(suite_path, ElectricalSuiteReport(status="PASS", projects=(report,)))
        write_model(self.source / "electrical.json", report.model_copy(update={"status": "FAIL"}))
        with self.assertRaisesRegex(ValueError, "disagree"):
            build_suite(self.root, suite_path)
        write_model(self.source / "electrical.json", report)
        read = read_model

        def change_after_suite_read(
            path: Path,
            model: type[ElectricalSuiteReport | ElectricalAnalysisReport],
        ) -> ElectricalSuiteReport | ElectricalAnalysisReport:
            loaded = read(path, model)
            if path == self.source / "electrical.json":
                write_model(path, loaded.model_copy(update={"status": "FAIL"}))
            return loaded

        with patch("kicad_tooling.hwrepo.electrical_charts.read_model", change_after_suite_read):
            batch = build_suite(self.root, suite_path)
        self.assertEqual(batch.reports[0].source_analysis_status, "PASS")

    def test_receipts_outside_build_are_rejected(self) -> None:
        self.complete()
        with self.assertRaisesRegex(ValueError, "under this repository"):
            build_charts(self.root, self.root / "templates/electrical")
        with self.assertRaises(ValueError):
            build_charts(self.root, self.source, self.root / "docs/charts")


if __name__ == "__main__":
    unittest.main()
