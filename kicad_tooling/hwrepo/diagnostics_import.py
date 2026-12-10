"""Dry-run import diagnosis and repair guidance."""

from __future__ import annotations

from collections import Counter
from contextlib import nullcontext
from pathlib import Path, PureWindowsPath

from .diagnostic_finding_support import (
    CHECKS_GUIDE,
    IMPORT_GUIDE,
    finding,
    quote_argument,
    report,
)
from .diagnostic_import_input_identity import (
    capture_import_cad_inputs,
    capture_import_diagnostic_inputs,
    closeout_import_diagnostic_inputs,
)
from .diagnostic_journal import DiagnosticJournal
from .diagnostic_operation_models import ImportDiagnosticRequest
from .diagnostics_models import DiagnosticFinding, DiagnosticReport
from .importing import import_project
from .repository import cad_dependencies, import_source_roots


def repository_guidance(issue: str, kicad_major: str | None = None) -> DiagnosticFinding:
    if issue.startswith("CAD_PATH: "):
        location, _, observed = issue.removeprefix("CAD_PATH: ").partition(": ")
        if "machine-local dependency" in observed:
            normalized = PureWindowsPath(observed).as_posix().casefold()
            installed = any(
                prefix in normalized
                for prefix in ("/usr/share/kicad/", "/applications/kicad/", "/program files/kicad/")
            )
            if installed:
                variable = (
                    "FOOTPRINT_DIR"
                    if "/footprints/" in normalized
                    else "SYMBOL_DIR"
                    if "/symbols/" in normalized
                    else "3DMODEL_DIR"
                    if "/3dmodels/" in normalized
                    else None
                )
                library = (
                    f"${{KICAD{kicad_major}_{variable}}}"
                    if kicad_major is not None and variable is not None
                    else "the pinned versioned KiCad library variable"
                )
                action = (
                    f"Replace the machine-specific installed-library prefix with {library}, "
                    "verify the named library exists in the pinned KiCad toolchain, and rerun "
                    "the portable check. Do not copy standard KiCad libraries into the project."
                )
            else:
                action = (
                    "Move the actual asset into this project or a declared shared library, update "
                    "the KiCad reference to a portable path, and verify it opens on another machine."
                )
        elif "undocumented path variable" in observed or "invalid versioned" in observed:
            action = (
                "Replace the legacy variable with the correct pinned KiCad library variable, "
                "or use a reviewed project-local asset via KIPRJMOD. Verify the target exists."
            )
        elif "case mismatch" in observed:
            action = (
                "Make the reference spelling match the file and every parent directory exactly; "
                "rerun the check on a case-sensitive host."
            )
        elif "missing dependency" in observed or "missing embedded model" in observed:
            action = (
                "Find and include the intended asset or correct the reference. Do not create "
                "a placeholder model solely to satisfy this check."
            )
        elif any(
            marker in observed
            for marker in (
                "not in this project's required_inputs",
                "no inventoried inputs",
                "outside this project's source_roots",
                "exposes unlisted files",
            )
        ):
            action = (
                "If this is board-local, add the asset under this project's source_roots and "
                "required_inputs. If multiple boards use it, move it into a registered "
                "libraries/<id>/ directory, declare its catalog ID and complete shared "
                "inventory in each board's project.json, then update the KiCad table."
            )
        else:
            action = "Correct the named KiCad dependency and rerun the selected portable check."
        return finding(
            "BLOCKING",
            "CAD_PATH",
            location or "KiCad source",
            observed or issue,
            action,
            IMPORT_GUIDE,
        )
    code, _, detail = issue.partition(": ")
    if code in {"TRACKED_GENERATED_OUTPUT", "TRACKED_LOCAL_STATE"}:
        action = (
            "Remove this generated/local file from the Git index, keep any needed local copy, "
            "and confirm the ignore rule and clean CI run."
        )
    elif code == "UNREGISTERED_DESIGN":
        action = "Register or import this separate native project as its own island."
    elif code == "TRACKED_UNMANAGED_ARTIFACT":
        action = (
            "Review whether this is authored source or a generated/vendor artifact. Put needed "
            "documentation images under docs/assets; keep build outputs under ignored build/, "
            "and remove prohibited files from the Git index."
        )
    elif code == "REPOSITORY_LOAD":
        action = (
            "Run 'python -B -m kicad_tooling.template doctor', repair Git or the named registry input, "
            "then rerun diagnostics."
        )
    else:
        action = "Inspect the named repository input and correct the source or declaration."
    return finding(
        "BLOCKING", code or "REPOSITORY", detail or "repository", issue, action, CHECKS_GUIDE
    )


def import_guidance(message: str) -> str:
    if "matching .kicad_sch or .kicad_pcb" in message:
        return (
            "This .kicad_pro has neither a matching schematic nor board. Find the complete "
            "saved project or choose the correct .kicad_pro. A board without a schematic can "
            "be imported as pcb_only; do not fabricate a missing design file."
        )
    if "Select an existing .kicad_pro" in message:
        return "Select the actual .kicad_pro file for one complete design, then preview again."
    if "outside the selected project directory" in message or "is not in the subpath of" in message:
        return (
            "Move the referenced sheet and its dependencies into this project, update its "
            "Sheetfile path in KiCad, then preview the import again. Do not silently drop the sheet."
        )
    if "Missing schematic sheet" in message:
        return (
            "Find the intended sheet, correct its Sheetfile spelling and case in KiCad, "
            "and verify the file is present before retrying."
        )
    if "Nonportable repository path" in message or "Case-colliding" in message:
        return (
            "Rename the source path to a portable, unique spelling and update every KiCad "
            "reference to it before retrying."
        )
    if "Linked source path" in message:
        return (
            "Replace the symlink with the actual reviewed project-local asset, or declare a "
            "shared library dependency, then preview again."
        )
    if "Source and destination directories must not overlap" in message:
        return "Use an external source copy and a distinct destination island, then preview again."
    if "variable" in message:
        return (
            "Resolve the sheet path to a reviewed project-local dependency, update Sheetfile "
            "in KiCad, and preview again."
        )
    return "Repair the named source or project selection, then rerun the dry-run import."


def diagnose_import_request(
    root: Path,
    request: ImportDiagnosticRequest,
    journal: DiagnosticJournal | None = None,
) -> DiagnosticReport:
    """Preview an import and group omissions without copying the candidate project."""
    source = request.source
    project_id = request.project_id
    toolchain_id = request.toolchain_id
    if journal is not None:
        journal.require_scope(root, project_id)
    root = root.resolve()
    with journal.stage("import-input-capture") if journal is not None else nullcontext():
        input_capture = capture_import_diagnostic_inputs(root, request)
    with journal.stage("import-preview") if journal is not None else nullcontext():
        preview = import_project(root, source, project_id, toolchain_id, dry_run=True)
        if journal is not None:
            journal.save_model("import-preview", preview)
    findings = [
        finding(
            "BLOCKING", "IMPORT", source.as_posix(), issue, import_guidance(issue), IMPORT_GUIDE
        )
        for issue in preview.issues
    ]
    cad_inputs = capture_import_cad_inputs(input_capture, preview)
    if preview.status == "PASS":
        major = (
            None
            if input_capture.selected_kicad_version is None
            else input_capture.selected_kicad_version.split(".")[0]
        )
        copied = frozenset(preview.copied_sha256)
        source_roots = import_source_roots(copied)
        if major is not None:
            for cad_input in cad_inputs.inputs:
                path = input_capture.source_root / cad_input.relative_path
                for issue in cad_dependencies(
                    input_capture.source_root,
                    path,
                    input_capture.source_root,
                    major,
                    copied,
                    frozenset(source_roots),
                    exposed_inputs=copied,
                    source_bytes=cad_input.file.content,
                ):
                    guidance = repository_guidance(issue, major)
                    location = f"{input_capture.source_root}/{guidance.location}"
                    findings.append(
                        finding(
                            "BLOCKING",
                            "CAD_PATH",
                            location,
                            guidance.observed,
                            guidance.action
                            + " Repair the original source, then preview import again.",
                            IMPORT_GUIDE,
                        )
                    )
    with journal.stage("import-input-identity-closeout") if journal is not None else nullcontext():
        closeout = closeout_import_diagnostic_inputs(input_capture, preview, cad_inputs)
        findings.extend(closeout.findings)
        if journal is not None:
            journal.save_model("import-input-identity", closeout.manifest)
    if preview.excluded:
        counts = Counter(preview.excluded.values())
        actions = {
            "generated export": "Regenerate working Gerbers, drills or other exports from the "
            "imported source under ignored build/; do not commit the old export.",
            "local state or build output": "Leave caches, preferences and prior build outputs "
            "behind. Recreate them locally only if needed.",
            "artifact restricted by repository hygiene; review separately": "Inspect the excluded list for authored documentation or assets. Move needed "
            "source into an allowed project path under an explicit team policy; keep vendor "
            "packages and generated media outside the source repository.",
            "separate nested project; import independently": "Preview and import that separate "
            "design using its own .kicad_pro and project ID.",
            "separate sibling project; import independently": "Preview and import that separate "
            "design using its own .kicad_pro and project ID.",
            "schematic outside the selected hierarchy": "Check whether this is an unused "
            "backup or a separate design. Never silently discard a sheet referenced "
            "by the selected schematic.",
        }
        for reason, count in sorted(counts.items()):
            examples = [name for name, value in preview.excluded.items() if value == reason][:3]
            findings.append(
                finding(
                    "REVIEW",
                    "IMPORT_EXCLUSIONS",
                    source.parent.as_posix(),
                    f"{count} excluded as {reason}; examples: {', '.join(examples)}",
                    actions.get(
                        reason, "Review the excluded list in import-preview.json before copying."
                    ),
                    IMPORT_GUIDE,
                )
            )
    command = (
        "python -B -m kicad_tooling.template "
        + ("diagnose" if any(row.severity == "BLOCKING" for row in findings) else "import-project")
        + f" --root {quote_argument(str(root))} --source {quote_argument(str(source))} "
        + f"--project-id {quote_argument(project_id)} "
        + f"--toolchain {quote_argument(toolchain_id)}"
    )
    return report(project_id, "import", findings, command, root=root)


def diagnose_import(
    root: Path,
    source: Path,
    project_id: str,
    toolchain_id: str,
    journal: DiagnosticJournal | None = None,
) -> DiagnosticReport:
    """Compatibility adapter for the former positional import-diagnosis API."""
    return diagnose_import_request(
        root,
        ImportDiagnosticRequest(source=source, project_id=project_id, toolchain_id=toolchain_id),
        journal,
    )
