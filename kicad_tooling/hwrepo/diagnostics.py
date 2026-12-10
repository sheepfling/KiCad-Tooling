"""Turn existing import, portable, and native findings into repair guidance."""

from __future__ import annotations

from contextlib import nullcontext
from pathlib import Path

from .catalog_source_documents import (
    CatalogSourceDocument,
)
from .contracts import read_model, repo_path
from .diagnostic_finding_support import (
    BOM_GUIDE,
    CHECKS_GUIDE,
    FIRST_BOARD_GUIDE,
    IMPORT_GUIDE,
    finding,
    quote_argument,
    report,
)
from .diagnostic_input_identity import (
    DiagnosticFileCapture,
    NativeSummaryCapture,
    capture_diagnostic_file,
    capture_native_summary,
    closeout_project_diagnostic_inputs,
)
from .diagnostic_journal import DiagnosticJournal
from .diagnostic_operation_models import ProjectDiagnosticRequest
from .diagnostics_bom import (
    bom_binding_findings,
    bom_findings,
    evaluate_bom_findings,
)
from .diagnostics_import import (
    diagnose_import,
    diagnose_import_request,
    import_guidance,
    repository_guidance,
)
from .diagnostics_models import DiagnosticFinding, DiagnosticReport
from .model_inventory import inspect_models
from .native_project_validation_models import ValidationSummary
from .part_catalog_models import PartsCatalog
from .project_configuration_sources import (
    ProjectConfigurationSelection,
    ProjectConfigurationSources,
    capture_project_configuration_by_id,
)
from .project_models import ProjectKind
from .project_static_pipeline import (
    ProjectStaticPipelineCapture,
    run_project_static_pipeline,
    run_project_static_pipeline_capture,
)
from .project_static_pipeline_models import (
    ProjectStaticPipelineReport,
    ProjectStaticPipelineRequest,
)

__all__ = (
    "bom_binding_findings",
    "bom_findings",
    "diagnose_import",
    "diagnose_import_request",
    "diagnose_project",
    "diagnose_project_request",
    "finding",
    "import_guidance",
    "native_findings",
    "portable_findings",
    "quote_argument",
    "report",
    "repository_guidance",
)


def portable_findings(
    root: Path,
    project_id: str,
    journal: DiagnosticJournal | None = None,
    portable_report: ProjectStaticPipelineReport | None = None,
    *,
    project_configuration_sources: ProjectConfigurationSources,
    project_configuration_selection: ProjectConfigurationSelection,
) -> list[DiagnosticFinding]:
    """Explain one portable report for the selected project's captured configuration."""
    project_configuration_selection.require_scope((project_id,), label="Project diagnosis")
    if project_configuration_selection.project(project_id) is not project_configuration_sources:
        raise ValueError("Diagnosis stages must share one captured project configuration")
    project_configuration_sources.require_current(root, label="Project diagnosis configuration")
    if portable_report is None:
        result = run_project_static_pipeline(
            root,
            ProjectStaticPipelineRequest(project_ids=(project_id,)),
            project_configuration_selection=project_configuration_selection,
        )
        if journal is not None:
            journal.save_model("portable", result)
    else:
        if portable_report.projects != (project_id,):
            raise ValueError("Captured portable report does not match the diagnosed project")
        result = portable_report
    project = project_configuration_sources.project
    manifest_path = repo_path(root, project.config)
    manifest = project_configuration_sources.entry.manifest
    config = project_configuration_sources.config
    contract_path = repo_path(manifest_path.parent, manifest.checks).relative_to(root).as_posix()
    findings = [
        finding(
            "BLOCKING",
            "ELECTRICAL_SETUP" if ": electrical:" in issue else "REGISTRY",
            config.electrical or contract_path if ": electrical:" in issue else "project/catalog",
            issue,
            (
                "Complete the pending requirements or review stale model bindings; "
                f"run kicad_tooling.template doctor --electrical --project-id {project_id} --format text. "
                f"Use kicad_tooling.electrical --project {project_id} --capture-inputs for unreviewed hash candidates; never refresh approvals automatically."
            )
            if ": electrical:" in issue
            else "Correct the named project manifest, inventory, or catalog record; rerun the selected check. "
            "Do not relax the contract to hide a source problem.",
            "docs/workflow/ELECTRICAL_ANALYSIS.md" if ": electrical:" in issue else CHECKS_GUIDE,
        )
        for issue in result.registry.issues
    ]
    findings.extend(
        repository_guidance(issue, config.kicad_version.split(".")[0])
        for issue in result.repository.issues
    )
    findings.extend(
        finding(
            "BLOCKING",
            issue.code,
            issue.location,
            issue.message,
            "Correct the authored product/catalog relationship, then regenerate and rerun "
            "the selected check.",
            "docs/workflow/PRODUCT_WORKFLOW.md",
        )
        for issue in result.product.issues
    )
    findings.extend(
        finding(
            "BLOCKING",
            "GENERATION",
            "generated view",
            issue,
            "Review the source records, regenerate ignored views with "
            "'python -B -m kicad_tooling.hardware generate', then rerun the check.",
            CHECKS_GUIDE,
        )
        for issue in result.generation.issues
    )
    for name, command in result.project_tests.commands.items():
        if command.returncode == 0:
            continue
        detail = command.error or "\n".join(command.stderr.strip().splitlines()[-16:])
        action = (
            "Check the island's tests/ directory and discoverable test_*.py files. Nested "
            "test directories need __init__.py; fix the named import or syntax error and rerun "
            "the selected check."
            if name == "discovery" or "none were discovered" in (command.error or "")
            else "Open the failing test and its assertion, repair the design or test fixture from "
            "the requirement, then rerun the selected verification. The complete test stderr "
            "is in this run's portable.json."
        )
        findings.append(
            finding(
                "BLOCKING",
                "PROJECT_TEST",
                name,
                detail or f"exit {command.returncode}",
                action,
                "tests/README.md",
            )
        )
    if config.kind in {ProjectKind.PCB, ProjectKind.SCHEMATIC} and config.electrical is None:
        findings.append(
            finding(
                "REVIEW",
                "ELECTRICAL_NOT_CONFIGURED",
                contract_path,
                "Grounding requirements, power budgets and transient/frequency analysis are not configured.",
                "Review applicability with the electrical owner. Start pending requirements with "
                f"kicad-team electrical --project {quote_argument(project_id)} --init; author reviewed "
                "limits or explicit not-applicable reasons, then run "
                f"kicad-team verify --project {quote_argument(project_id)} --depth electrical. "
                "A portable/native PASS does not assess these missing requirements.",
                "docs/workflow/ELECTRICAL_ANALYSIS.md",
            )
        )
    if config.kind is ProjectKind.PCB_ONLY:
        findings.append(
            finding(
                "REVIEW",
                "PCB_ONLY_SCOPE",
                project.config,
                "Board-only validation has no schematic, ERC, netlist, or native assembly BOM.",
                "Capture the board with DRC, then create or adopt an authoritative schematic "
                "before product or manufacturing release.",
                IMPORT_GUIDE,
            )
        )
    elif config.kind is ProjectKind.PCB and config.validation.kind is ProjectKind.PCB:
        if not config.validation.components:
            findings.append(
                finding(
                    "BLOCKING",
                    "EMPTY_COMPONENT_CONTRACT",
                    contract_path,
                    "The independent component contract is empty.",
                    "Have an engineer author and review expected references, values, footprints "
                    f"and nets in {contract_path} from design requirements; do not copy the "
                    "export merely to make the check pass.",
                    FIRST_BOARD_GUIDE,
                )
            )
        if not config.validation.nets:
            findings.append(
                finding(
                    "REVIEW",
                    "EMPTY_NET_CONTRACT",
                    contract_path,
                    "The independent expected-net list is empty.",
                    "Check the circuit requirements and author the expected nets in "
                    f"{contract_path}. A deliberately net-free design needs an explicit "
                    "engineering review; do not copy the exported netlist as test truth.",
                    FIRST_BOARD_GUIDE,
                )
            )
        if not manifest.component_identity.required:
            findings.append(
                finding(
                    "REVIEW",
                    "PART_ID_SCOPE",
                    project.config,
                    "Controlled component identity is not yet required for this project.",
                    "Assign stable PART_ID fields and reviewed catalog records before generating "
                    "a purchasing BOM or preparing a release.",
                    BOM_GUIDE,
                )
            )
        if manifest.release_exports is None:
            findings.append(
                finding(
                    "REVIEW",
                    "EXPORT_SETTINGS",
                    project.config,
                    "No release export settings are declared.",
                    "Review layer, drill-origin and placement settings, then declare "
                    "release_exports before a manufacturing export.",
                    "docs/workflow/RELEASE_READINESS.md",
                )
            )
    if config.kind in {ProjectKind.PCB, ProjectKind.PCB_ONLY}:
        try:
            with journal.stage("model-inventory") if journal is not None else nullcontext():
                model_inventory = inspect_models(root, config)
                if journal is not None:
                    journal.save_model("models", model_inventory)
                findings.extend(model_inventory.findings)
        except (OSError, ValueError) as exc:
            findings.append(
                finding(
                    "BLOCKING",
                    "MODEL_INVENTORY",
                    project.config,
                    str(exc),
                    "Repair the selected board or its declared model paths, then rerun diagnostics. "
                    "Model inspection does not require a native runner or approve mechanical fit.",
                    "docs/workflow/THREE_D_WORKFLOW.md",
                )
            )
    project_configuration_sources.require_current(root, label="Project diagnosis configuration")
    return findings


def _stale_portable_capture_finding(
    root: Path,
    capture: ProjectStaticPipelineCapture,
) -> DiagnosticFinding | None:
    try:
        capture.require_current(root)
    except (OSError, ValueError) as exc:
        return finding(
            "BLOCKING",
            "STALE_PORTABLE_REPORT",
            "repository",
            str(exc),
            "Rerun the portable project checks against one stable checkout snapshot before using this report for repair guidance.",
            CHECKS_GUIDE,
        )
    return None


def native_findings(
    path: Path,
    project_id: str,
    root: Path | None = None,
    journal: DiagnosticJournal | None = None,
    *,
    project_configuration_sources: ProjectConfigurationSources | None = None,
    summary_capture: NativeSummaryCapture | None = None,
) -> list[DiagnosticFinding]:
    if root is not None:
        root = root.resolve()
    configuration_sources = project_configuration_sources
    summary_path = (
        summary_capture.path
        if summary_capture is not None
        else (path / "summary.json" if path.is_dir() else path)
    )
    try:
        if summary_capture is None:
            summary = read_model(summary_path, ValidationSummary)
        elif summary_capture.summary is None:
            raise ValueError(summary_capture.issue or "Native summary could not be captured")
        else:
            summary = summary_capture.summary
    except (OSError, ValueError, TypeError) as exc:
        return [
            finding(
                "BLOCKING",
                "NATIVE_REPORT",
                str(summary_path),
                str(exc),
                "Select this project's native summary.json from a fresh KiCad check.",
                CHECKS_GUIDE,
            )
        ]
    if journal is not None:
        journal.save_model("native-summary", summary)
    if summary.project_id != project_id:
        return [
            finding(
                "BLOCKING",
                "NATIVE_REPORT",
                str(summary_path),
                f"Report project is {summary.project_id!r}, expected {project_id!r}.",
                "Use the report from the selected project and exact checked source.",
                CHECKS_GUIDE,
            )
        ]
    findings: list[DiagnosticFinding] = []
    captured_native_artifacts = (
        {}
        if summary_capture is None
        else {item.identity.path.name: item for item in summary_capture.consumed_artifacts}
    )
    if summary_capture is not None:
        findings.extend(
            finding(
                "BLOCKING",
                "NATIVE_REPORT",
                issue.partition(":")[0],
                issue,
                "Capture the declared native report files together in a fresh output directory, then rerun diagnosis.",
                CHECKS_GUIDE,
            )
            for issue in summary_capture.artifact_issues
        )
    if root is not None:
        scope = summary.checks.get("source_scope")
        if scope is None or not scope.source_hashes:
            findings.append(
                finding(
                    "BLOCKING",
                    "NATIVE_SOURCE",
                    str(summary_path),
                    "The native report has no declared source hashes.",
                    "Run a fresh selected native check; do not use an unbound report to guide "
                    "release or BOM decisions.",
                    CHECKS_GUIDE,
                )
            )
        else:
            from .project_source_hashes import hash_project_sources as hashes

            try:
                if configuration_sources is None:
                    configuration_sources = capture_project_configuration_by_id(root, project_id)
                if configuration_sources.project.id != project_id:
                    raise ValueError(
                        "Captured project configuration does not match the report scope"
                    )
                configuration_sources.require_current(root, label="Native diagnosis configuration")
                config = configuration_sources.config
                current = hashes(root, config.source_roots)
                if current != scope.source_hashes:
                    findings.append(
                        finding(
                            "BLOCKING",
                            "STALE_NATIVE_REPORT",
                            str(summary_path),
                            "The declared design files differ from those checked in this native report.",
                            "Run a fresh native check against the current source before using its "
                            "ERC, DRC or netlist findings to guide repairs.",
                            CHECKS_GUIDE,
                        )
                    )
            except (OSError, ValueError, StopIteration) as exc:
                findings.append(
                    finding(
                        "BLOCKING",
                        "NATIVE_SOURCE",
                        str(summary_path),
                        str(exc),
                        "Repair project discovery or the declared source inventory, then rerun "
                        "native validation.",
                        CHECKS_GUIDE,
                    )
                )
    for name, check in summary.checks.items():
        if check.status == "PASS":
            continue
        observed = check.error or f"{name} status is {check.status}"
        if name in {"erc", "drc"}:
            if summary_capture is None:
                from .native_report_parsing import native_report_examples

                examples = native_report_examples(summary_path.parent / f"{name}.json", name)
            else:
                from .native_report_parsing import native_report_examples_from_bytes

                artifact = captured_native_artifacts.get(f"{name}.json")
                expected_sha256 = summary.artifacts_sha256.get(f"{name}.json")
                if artifact is None:
                    examples = ()
                elif expected_sha256 != artifact.identity.sha256:
                    findings.append(
                        finding(
                            "BLOCKING",
                            "STALE_NATIVE_REPORT",
                            str(artifact.identity.path),
                            "Native report detail bytes differ from the summary artifact inventory.",
                            "Capture a fresh native report directory and rerun diagnosis.",
                            CHECKS_GUIDE,
                        )
                    )
                    examples = ()
                else:
                    examples = native_report_examples_from_bytes(artifact.content, name)
            if examples:
                observed += "; examples: " + "; ".join(examples)
            if "Disabled-check inventory changed" in observed:
                setup = (
                    "Schematic Setup's ERC settings"
                    if name == "erc"
                    else "Board Setup's DRC settings"
                )
                action = (
                    f"In KiCad {setup}, enable the named disabled checks, then resolve "
                    "resulting findings. Do not change the "
                    "development contract to mirror disabled defaults."
                )
            else:
                action = (
                    f"Inspect {summary_path.parent / (name + '.json')} for each violation, "
                    "unconnected item, parity error or exclusion; correct the design and rerun "
                    "into a fresh output directory."
                )
            guide = IMPORT_GUIDE
        elif name == "netlist":
            contract_path = "the project's declared tests contract"
            if root is not None and configuration_sources is not None:
                try:
                    if configuration_sources.project.id != project_id:
                        raise ValueError(
                            "Captured project configuration does not match the report scope"
                        )
                    manifest_path = repo_path(root, configuration_sources.project.config)
                    manifest = configuration_sources.entry.manifest
                    contract_path = (
                        repo_path(manifest_path.parent, manifest.checks)
                        .relative_to(root)
                        .as_posix()
                    )
                except (OSError, ValueError, StopIteration):
                    pass
            action = (
                "Compare the native export with independently reviewed component and net "
                f"expectations in {contract_path}. Fix the design or correct a reviewed "
                "requirement; do not blindly copy observed nets into the contract."
            )
            guide = "tests/README.md"
        elif name in {"preflight", "toolchain", "source_scope"}:
            action = (
                "Run 'python -B -m kicad_tooling.template doctor --native --toolchain <id>', "
                "check the manifest's exact KiCad version and required inputs, then rerun."
            )
            guide = CHECKS_GUIDE
        elif name == "source_unchanged":
            action = (
                "Close KiCad, preserve the changed source, and rerun from a stable source state."
            )
            guide = CHECKS_GUIDE
        else:
            action = (
                f"Open {summary_path.parent / (name + '.command.json')} for the exact KiCad "
                "invocation, stdout and stderr; repair the named source or export setting, "
                "then rerun into a fresh output directory."
            )
            guide = CHECKS_GUIDE
        location = summary_path.parent / f"{name}.json" if name in {"erc", "drc"} else summary_path
        findings.append(
            finding("BLOCKING", "NATIVE_" + name.upper(), str(location), observed, action, guide)
        )
    if summary.status == "FAIL" and not any(
        check.status != "PASS" for check in summary.checks.values()
    ):
        findings.append(
            finding(
                "BLOCKING",
                "NATIVE_REPORT",
                str(summary_path),
                "Native summary failed but contains no failed check to explain why.",
                "Inspect the full native output and rerun with a fresh directory; retain this "
                "diagnostic log if the tool itself is faulty.",
                CHECKS_GUIDE,
            )
        )
    return findings


def diagnose_project_request(
    root: Path,
    request: ProjectDiagnosticRequest,
    journal: DiagnosticJournal | None = None,
    *,
    project_configuration_sources: ProjectConfigurationSources | None = None,
    project_configuration_selection: ProjectConfigurationSelection | None = None,
    portable_capture: ProjectStaticPipelineCapture | None = None,
) -> DiagnosticReport:
    """Give one project a portable check and optional native/BOM follow-up."""
    project_id = request.project_id
    native_report = request.native_report
    bom = request.bom
    configuration_sources = project_configuration_sources
    configuration_selection = project_configuration_selection
    parts_catalog: CatalogSourceDocument[PartsCatalog] | None = None
    portable_capture_for_manifest = portable_capture
    native_capture: NativeSummaryCapture | None = None
    bom_capture: DiagnosticFileCapture | None = None
    bom_capture_issue: str | None = None
    netlist_capture: DiagnosticFileCapture | None = None
    netlist_capture_issue: str | None = None
    findings: list[DiagnosticFinding] = []
    if journal is not None:
        journal.require_scope(root, project_id)
    root = root.resolve()
    try:
        with journal.stage("project-selection") if journal is not None else nullcontext():
            if configuration_selection is None:
                if configuration_sources is None:
                    configuration_sources = capture_project_configuration_by_id(root, project_id)
                configuration_selection = ProjectConfigurationSelection.from_project(
                    configuration_sources
                )
            else:
                configuration_selection.require_scope((project_id,), label="Project diagnosis")
                if configuration_sources is None:
                    configuration_sources = configuration_selection.project(project_id)
            if configuration_sources is None:
                raise ValueError("Project configuration capture is unavailable for diagnosis")
            if configuration_sources.project.id != project_id:
                raise ValueError(
                    "Captured project configuration does not match the diagnosis scope"
                )
            if configuration_selection.project(project_id) is not configuration_sources:
                raise ValueError("Diagnosis stages must share one captured project configuration")
            configuration_sources.require_current(root, label="Project diagnosis configuration")
            selected = (project_id,)
        with journal.stage("portable") if journal is not None else nullcontext():
            if portable_capture is None:
                try:
                    portable_capture = run_project_static_pipeline_capture(
                        root,
                        ProjectStaticPipelineRequest(project_ids=selected),
                        project_configuration_selection=configuration_selection,
                    )
                except (OSError, ValueError, StopIteration) as exc:
                    findings = [
                        finding(
                            "BLOCKING",
                            "PORTABLE_CAPTURE",
                            "repository",
                            str(exc),
                            "Repair the checkout source inventory so one stable portable-check snapshot can be captured, then rerun diagnosis.",
                            CHECKS_GUIDE,
                        )
                    ]
            portable_capture_for_manifest = portable_capture
            if portable_capture is not None:
                if journal is not None:
                    journal.save_model("portable", portable_capture.report)
                if portable_capture.project_configuration_selection is not configuration_selection:
                    findings = [
                        finding(
                            "BLOCKING",
                            "STALE_PORTABLE_REPORT",
                            "repository",
                            "Portable report and diagnosis do not share the same captured project configuration.",
                            "Rerun the portable project checks with the selected diagnosis configuration before using the report.",
                            CHECKS_GUIDE,
                        )
                    ]
                    portable_capture = None
                else:
                    stale = _stale_portable_capture_finding(root, portable_capture)
                    if stale is not None:
                        findings = [stale]
                        portable_capture = None
                    else:
                        findings = portable_findings(
                            root,
                            selected[0],
                            journal,
                            portable_capture.report,
                            project_configuration_sources=configuration_sources,
                            project_configuration_selection=configuration_selection,
                        )
    except (OSError, ValueError, TypeError) as exc:
        if journal is not None:
            journal.event("discovery", "HANDLED", f"{type(exc).__name__}: {exc}")
        findings = [
            finding(
                "BLOCKING",
                "DISCOVERY",
                "catalog/projects.json",
                str(exc),
                "Repair project discovery or the selected project ID, then rerun diagnostics.",
                CHECKS_GUIDE,
            )
        ]
    if native_report is not None:
        with journal.stage("native-report") if journal is not None else nullcontext():
            native_capture = capture_native_summary(native_report)
            findings.extend(
                native_findings(
                    native_report,
                    project_id,
                    root,
                    journal,
                    project_configuration_sources=configuration_sources,
                    summary_capture=native_capture,
                )
            )
    if bom is not None:
        with journal.stage("bom") if journal is not None else nullcontext():
            try:
                bom_capture = capture_diagnostic_file(bom)
            except (OSError, ValueError) as exc:
                bom_capture_issue = f"{type(exc).__name__}: {exc}"
            if native_capture is not None and native_capture.summary is not None:
                try:
                    netlist_capture = capture_diagnostic_file(
                        native_capture.path.parent / "netlist.xml"
                    )
                except (OSError, ValueError) as exc:
                    netlist_capture_issue = f"{type(exc).__name__}: {exc}"
            findings.extend(
                bom_binding_findings(
                    root,
                    project_id,
                    bom,
                    native_report,
                    project_configuration_sources=configuration_sources,
                    native_capture=native_capture,
                    bom_capture=bom_capture,
                    bom_capture_issue=bom_capture_issue,
                    netlist_capture=netlist_capture,
                    netlist_capture_issue=netlist_capture_issue,
                )
            )
            bom_evaluation = evaluate_bom_findings(
                root,
                bom,
                project_configuration_sources=configuration_sources,
                bom_capture=bom_capture,
                bom_capture_issue=bom_capture_issue,
            )
            findings.extend(bom_evaluation.findings)
            parts_catalog = bom_evaluation.parts_catalog
    input_closeout = closeout_project_diagnostic_inputs(
        root=root,
        project_id=project_id,
        configuration_sources=configuration_sources,
        portable_capture=portable_capture_for_manifest,
        native_capture=native_capture,
        netlist_capture=netlist_capture,
        netlist_capture_issue=netlist_capture_issue,
        bom_capture=bom_capture,
        bom_capture_issue=bom_capture_issue,
        parts_catalog=parts_catalog,
        native_report_provided=native_report is not None,
        bom_provided=bom is not None,
        existing_findings=findings,
        checks_guide=CHECKS_GUIDE,
        bom_guide=BOM_GUIDE,
    )
    findings.extend(input_closeout.findings)
    follow_up_command: str | None = None
    if any(row.code in {"STALE_NATIVE_REPORT", "NATIVE_REPORT"} for row in findings):
        next_command = (
            f"python -B -m kicad_tooling.verify --root {quote_argument(str(root))} "
            f"--project {quote_argument(project_id)} --depth native"
        )
        if bom is not None:
            follow_up_command = (
                f"python -B -m kicad_tooling.template diagnose --root {quote_argument(str(root))} "
                f"--project-id {quote_argument(project_id)} "
                f"--native-report FRESH_NATIVE_DIR --bom {quote_argument(str(bom))}"
            )
    elif any(row.severity == "BLOCKING" for row in findings):
        next_command = (
            f"python -B -m kicad_tooling.template diagnose --root {quote_argument(str(root))} "
            f"--project-id {quote_argument(project_id)}"
        )
        if native_report is not None:
            next_command += f" --native-report {quote_argument(str(native_report))}"
        if bom is not None:
            next_command += f" --bom {quote_argument(str(bom))}"
    else:
        next_command = (
            f"python -B -m kicad_tooling.verify --root {quote_argument(str(root))} "
            f"--project {quote_argument(project_id)}"
        )
    result = report(project_id, "project", findings, next_command, follow_up_command, root=root)
    if journal is not None:
        journal.save_model("input-identity", input_closeout.manifest)
    return result


def diagnose_project(
    root: Path,
    project_id: str,
    native_report: Path | None = None,
    bom: Path | None = None,
    journal: DiagnosticJournal | None = None,
    portable_report: ProjectStaticPipelineReport | None = None,
) -> DiagnosticReport:
    """Compatibility adapter; an unbound legacy report is replaced by a fresh capture."""
    if portable_report is not None and journal is not None:
        journal.event(
            "portable-report",
            "UNBOUND",
            "Legacy portable report has no source provenance; diagnosis will rerun the portable lane.",
        )
    request = ProjectDiagnosticRequest(
        project_id=project_id,
        native_report=native_report,
        bom=bom,
    )
    return diagnose_project_request(root, request, journal)
