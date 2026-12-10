"""Build source-bound chart and CSV review artifacts from saved electrical runs."""

from __future__ import annotations

import csv
import importlib.util
from collections.abc import Mapping
from pathlib import Path
from uuid import uuid4

from kicad_tooling.hwrepo.analysis_state_models import AnalysisNotApplicable, AnalysisPending
from kicad_tooling.hwrepo.electrical_simulation_models import (
    FrequencyAnalysis,
    HighFrequencyAnalysis,
    PowerAnalysis,
    TransientAnalysis,
)
from kicad_tooling.hwrepo.grounding_models import GroundingAnalysis

from .contract_coach import receipt_directory
from .contract_coach_models import ContractCoachReport
from .contracts import read_model, repo_path, write_model
from .electrical_analysis_contract_models import ElectricalAnalysisContract
from .electrical_artifact_access import (
    checked_artifact,
    read_electrical_artifact,
    read_electrical_artifact_model,
    require_electrical_report_directory,
    source_receipt,
)
from .electrical_chart_interactive import case_traces, render_chart_index, render_interactive_chart
from .electrical_chart_models import (
    ElectricalChartCase,
    ElectricalChartSourceRequirements,
    ElectricalChartsReport,
    ElectricalChartsSuiteReport,
)
from .electrical_plot import render_case
from .electrical_report_models import (
    ElectricalAnalysisReport,
    ElectricalCheck,
    ElectricalSuiteReport,
)
from .electrical_simulation_cases import simulation_cases
from .evidence import digest
from .model_primitives import Digest, RepositoryPath
from .report_receipt_access import LoadedReportReceipt, read_report_receipt
from .waveform_data import WaveformData, parse_waveform_bytes


def _input_freshness(
    root: Path,
    expected: Mapping[RepositoryPath, Digest],
    recorded: Mapping[RepositoryPath, Digest],
) -> str:
    """Show whether each case input still matches both saved bindings and disk."""
    states: list[str] = []
    for name, expected_sha256 in sorted(expected.items()):
        if recorded.get(name) != expected_sha256:
            states.append(f"{name}: UNAVAILABLE (missing or inconsistent analysis input binding)")
            continue
        try:
            observed_sha256 = digest(repo_path(root, name))
        except FileNotFoundError:
            states.append(f"{name}: MISSING")
        except (OSError, ValueError):
            states.append(f"{name}: UNAVAILABLE")
        else:
            state = "CURRENT" if observed_sha256 == expected_sha256 else "CHANGED"
            observed = "" if state == "CURRENT" else f" (observed SHA-256 {observed_sha256})"
            states.append(f"{name}: {state}{observed}")
    return "; ".join(states) or "UNAVAILABLE (no bound inputs)"


def _high_frequency_context(
    contract: ElectricalAnalysisContract, case_id: str
) -> tuple[tuple[str, str], ...]:
    """Expose the exact shared high-frequency settings on their case pages."""
    high_frequency: HighFrequencyAnalysis | AnalysisNotApplicable | AnalysisPending = (
        contract.high_frequency
    )
    if high_frequency.mode != "required":
        return ()
    case_ids = {case.id.casefold() for case in (*high_frequency.sweeps, *high_frequency.waveforms)}
    if case_id.casefold() not in case_ids:
        return ()
    return (
        ("High-frequency basis", high_frequency.basis),
        ("Authored reference frequency (Hz)", str(high_frequency.frequency_hz)),
        ("Authored rise time (s)", str(high_frequency.rise_time_s)),
    )


def waveform_csv(path: Path, data: WaveformData) -> None:
    """Keep the full precision native samples, including AC real/imaginary pairs."""
    with path.open("w", newline="", encoding="utf-8") as stream:
        writer = csv.writer(stream)
        axis_unit = "s" if data.axis_name == "time" else "Hz"
        header = [f"{data.axis_name}_{axis_unit}"]
        for series in data.series:
            header.extend(
                (f"{series.name}.real [{series.unit}]", f"{series.name}.imag [{series.unit}]")
            )
        writer.writerow(header)
        for index, value in enumerate(data.axis):
            row = [format(value, ".17g")]
            for series in data.series:
                row.extend(
                    (
                        format(series.values[index].real, ".17g"),
                        format(series.values[index].imag, ".17g"),
                    )
                )
            writer.writerow(row)


def case_saved_checks(
    report: ElectricalAnalysisReport, case: TransientAnalysis | FrequencyAnalysis
) -> tuple[tuple[ElectricalCheck, ...], tuple[str, ...]]:
    """Select exact case checks and name expected measure records that are absent."""
    expected = tuple(
        check_id
        for measure in case.measures
        for check_id in (f"{case.id}/{measure.id}", f"{case.id}/{measure.id}/coverage")
    )
    if isinstance(case, TransientAnalysis):
        expected += tuple(f"{case.id}/{measure.id}" for measure in case.delay_measures)
    checks = tuple(
        check
        for check in report.checks
        if check.id == case.id or check.id.startswith(f"{case.id}/")
    )
    present = {check.id for check in checks}
    missing = tuple(dict.fromkeys(check_id for check_id in expected if check_id not in present))
    return checks, missing


def grounding_csv(
    path: Path, contract: GroundingAnalysis, observed: ContractCoachReport | None
) -> None:
    nets: Mapping[str, tuple[str, ...]] = (
        observed.observed.nets if observed is not None and observed.observed is not None else {}
    )
    with path.open("w", newline="", encoding="utf-8") as stream:
        writer = csv.writer(stream)
        writer.writerow(("declared_net", "pin", "observed_net", "status", "note"))
        for domain in contract.domains:
            for pin in domain.pins:
                actual = next((name for name, pins in nets.items() if pin in pins), "")
                status = (
                    "MATCH"
                    if actual == domain.net
                    else ("MISSING_OR_DIFFERENT" if observed is not None else "UNVERIFIED")
                )
                writer.writerow((domain.net, pin, actual, status, "Declared schematic coverage"))
            for pin in sorted(set(nets.get(domain.net, ())) - set(domain.pins)):
                writer.writerow((domain.net, pin, domain.net, "UNDECLARED", "Review extra pin"))
        for component, reason in sorted(contract.exempt_components.items()):
            writer.writerow(("", component, "", "EXEMPT", reason))


def power_csv(path: Path, contract: PowerAnalysis) -> None:
    with path.open("w", newline="", encoding="utf-8") as stream:
        writer = csv.writer(stream)
        writer.writerow(
            (
                "rail",
                "voltage_v",
                "steady_load_a",
                "startup_load_a",
                "continuous_limit_a",
                "peak_limit_a",
                "peak_duration_limit_s",
                "longest_startup_s",
                "basis",
            )
        )
        for rail in contract.rails:
            writer.writerow(
                (
                    rail.id,
                    rail.voltage_v,
                    sum(load.steady_a for load in rail.loads),
                    sum(max(load.steady_a, load.startup_a) for load in rail.loads),
                    rail.continuous_limit_a,
                    rail.peak_limit_a,
                    rail.peak_duration_limit_s,
                    max(load.startup_s for load in rail.loads),
                    rail.basis,
                )
            )


def build_charts(root: Path, receipt: Path, output: Path | None = None) -> ElectricalChartsReport:
    """Render existing checked waveform artifacts; never run KiCad or ngspice."""
    root = root.resolve()
    source = source_receipt(root, receipt)
    loaded_report = read_report_receipt(source / "electrical.json", ElectricalAnalysisReport)
    return _build_charts_from_loaded_report(root, source, loaded_report, output)


def _build_charts_from_loaded_report(
    root: Path,
    source: Path,
    loaded_report: LoadedReportReceipt[ElectricalAnalysisReport],
    output: Path | None,
) -> ElectricalChartsReport:
    report_path = loaded_report.path
    report = loaded_report.report
    report_hash = loaded_report.sha256
    require_electrical_report_directory(root, source, report)
    requirements = read_electrical_artifact_model(
        source, report, "requirements.json", ElectricalAnalysisContract
    )
    requirements_sha256 = requirements.sha256
    contract = requirements.model
    if contract.project_id != report.project_id:
        raise ValueError("Analysis and requirements project IDs differ")
    cases = simulation_cases(contract)
    # Dependency is optional for verification; fail with a precise install command
    # when charting is requested and waveform cases actually exist.
    if cases and importlib.util.find_spec("matplotlib") is None:
        raise ValueError("Install chart support with python -m pip install -e '.[charts]'")
    directory = receipt_directory(
        root,
        report.project_id,
        output or (Path("build/electrical-charts") / f"{report.project_id}-{uuid4().hex[:12]}"),
    )
    results: list[ElectricalChartCase] = []
    ground: str | None = None
    power: str | None = None
    grounding: GroundingAnalysis | AnalysisNotApplicable | AnalysisPending = contract.grounding
    power_analysis: PowerAnalysis | AnalysisNotApplicable | AnalysisPending = contract.power
    if grounding.mode == "required":
        observed: ContractCoachReport | None = None
        if "netlist-evidence.json" in report.artifacts_sha256:
            observed = read_electrical_artifact_model(
                source, report, "netlist-evidence.json", ContractCoachReport
            ).model
            if observed.project_id != report.project_id:
                raise ValueError("Grounding capture belongs to another project")
        ground = "grounding.csv"
        grounding_csv(directory / ground, grounding, observed)
    if power_analysis.mode == "required":
        power = "power.csv"
        power_csv(directory / power, power_analysis)
    for case in cases:
        raw_name = f"{case.id}/waveforms.raw"
        if raw_name not in report.artifacts_sha256 and not (source / raw_name).exists():
            results.append(
                ElectricalChartCase(
                    id=case.id,
                    status="FAIL" if report.status == "PASS" else "SKIPPED",
                    detail="No retained waveform; inspect the analysis receipt.",
                )
            )
            continue
        try:
            waveform = read_electrical_artifact(source, report, raw_name)
            data = parse_waveform_bytes(
                waveform.content, "time" if case.analysis == "tran" else "frequency"
            )
            csv_name, png_name, svg_name, html_name = (
                f"{case.id}.{extension}" for extension in ("csv", "png", "svg", "html")
            )
            waveform_csv(directory / csv_name, data)
            render_case(data, case, directory / png_name, directory / svg_name)
            traces = case_traces(data, case)
            saved_checks, missing_checks = case_saved_checks(report, case)
            source_hashes = "; ".join(
                f"{path}: {sha256}" for path, sha256 in sorted(case.source_sha256.items())
            )
            model_hashes = "; ".join(
                f"{path}: {sha256}" for path, sha256 in sorted(case.model_sha256.items())
            )
            (directory / html_name).write_text(
                render_interactive_chart(
                    f"{case.id} · {report.project_id}",
                    "time" if case.analysis == "tran" else "frequency",
                    traces,
                    (
                        ("Analysis status", report.status),
                        ("Analysis receipt SHA-256", report_hash),
                        ("Requirements SHA-256", requirements_sha256),
                        ("Waveform SHA-256", waveform.sha256),
                        ("Case basis", case.basis),
                        *_high_frequency_context(contract, case.id),
                        ("Bound design source SHA-256", source_hashes),
                        ("Bound model input SHA-256", model_hashes),
                        (
                            "Design source state at chart export",
                            _input_freshness(root, case.source_sha256, report.input_sha256),
                        ),
                        (
                            "Model input state at chart export",
                            _input_freshness(root, case.model_sha256, report.input_sha256),
                        ),
                        (
                            "Display samples",
                            ", ".join(f"{t.label}: {len(t.x)} of {len(data.axis)}" for t in traces),
                        ),
                    ),
                    (
                        ("Full CSV", csv_name),
                        ("Static PNG", png_name),
                        ("Static SVG", svg_name),
                        ("Chart index", "index.html"),
                    ),
                    checks=saved_checks,
                    missing_checks=missing_checks,
                ),
                encoding="utf-8",
            )
            results.append(
                ElectricalChartCase(
                    id=case.id,
                    status="PASS",
                    samples=len(data.axis),
                    waveform_sha256=waveform.sha256,
                    csv=csv_name,
                    png=png_name,
                    svg=svg_name,
                    html=html_name,
                    detail="Chart and full precision series exported from the retained waveform.",
                )
            )
        except (OSError, RuntimeError, ValueError) as exc:
            results.append(ElectricalChartCase(id=case.id, status="FAIL", detail=str(exc)))
    status = (
        "FAIL"
        if any(item.status == "FAIL" for item in results)
        else "PARTIAL"
        if any(item.status == "SKIPPED" for item in results)
        else "PASS"
    )
    # Preserve the evidence boundary if files change while large charts render.
    if digest(report_path) != report_hash:
        raise ValueError("Analysis report changed during chart export")
    checked_artifact(source, report, "requirements.json")
    if ground is not None and "netlist-evidence.json" in report.artifacts_sha256:
        checked_artifact(source, report, "netlist-evidence.json")
    for item in results:
        if item.status == "PASS":
            checked_artifact(source, report, f"{item.id}/waveforms.raw")
    (directory / "index.html").write_text(
        render_chart_index(report.project_id, report_hash, tuple(results)), encoding="utf-8"
    )
    output_report = ElectricalChartsReport(
        project_id=report.project_id,
        status=status,
        source_analysis_status=report.status,
        source_receipt=str(source),
        source_report_sha256=report_hash,
        source_requirements=ElectricalChartSourceRequirements(
            requirements_sha256=requirements_sha256,
            grounding_mode=contract.grounding.mode,
            power_mode=contract.power.mode,
        ),
        run_directory=str(directory),
        cases=tuple(results),
        viewer_index="index.html",
        grounding_csv=ground,
        power_csv=power,
        artifacts_sha256={
            item.relative_to(directory).as_posix(): digest(item)
            for item in sorted(directory.rglob("*"))
            if item.is_file()
        },
        next_actions=(
            "Review charts with the declared acceptance limits and the original analysis receipt.",
            "A chart is a view of saved simulation data, not physical validation.",
        ),
    )
    write_model(directory / "charts.json", output_report)
    return output_report


def build_suite(root: Path, suite: Path, output: Path | None = None) -> ElectricalChartsSuiteReport:
    root = root.resolve()
    requested = suite if suite.is_absolute() else root / suite
    try:
        relative = requested.relative_to(root)
    except ValueError as exc:
        raise ValueError("Electrical suite must be saved under this repository's build/") from exc
    if not relative.parts or relative.parts[0] != "build":
        raise ValueError("Electrical suite must be saved under this repository's build/")
    path = repo_path(root, relative.as_posix())
    summary = read_model(path, ElectricalSuiteReport)
    if not summary.projects:
        raise ValueError("Electrical suite contains no project receipts")
    directory = receipt_directory(
        root, "suite", output or (Path("build/electrical-charts") / f"suite-{uuid4().hex[:12]}")
    )
    reports_list: list[ElectricalChartsReport] = []
    for project in summary.projects:
        selected_receipt = project.repository_receipt_directory or project.run_directory
        source = source_receipt(root, Path(selected_receipt))
        loaded_report = read_report_receipt(source / "electrical.json", ElectricalAnalysisReport)
        if loaded_report.report != project:
            raise ValueError(f"Suite and retained analysis disagree for {project.project_id}")
        reports_list.append(
            _build_charts_from_loaded_report(
                root, source, loaded_report, directory / project.project_id
            )
        )
    reports = tuple(reports_list)
    status = (
        "FAIL"
        if any(item.status == "FAIL" for item in reports)
        else "PARTIAL"
        if any(item.status == "PARTIAL" for item in reports)
        else "PASS"
    )
    result = ElectricalChartsSuiteReport(
        status=status, run_directory=str(directory), reports=reports
    )
    write_model(directory / "suite.json", result)
    return result
