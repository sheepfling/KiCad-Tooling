"""Rehearse a prepared source corpus with installed tooling and disposable projects.

Consumes the disk-kit v0.7 queue as data; never executes downloaded Python.
Run with the Python environment containing the tooling version being evaluated.
"""

from __future__ import annotations

import argparse
import hashlib
import importlib.metadata
import json
import os
import re
import shutil
import subprocess
import sys
import time
from concurrent.futures import ThreadPoolExecutor, as_completed
from datetime import UTC, datetime
from itertools import repeat
from pathlib import Path, PurePosixPath

from pydantic import JsonValue

import kicad_tooling
from kicad_tooling.git import git_output, run_git_text
from kicad_tooling.hwrepo.contracts import repo_path as inside
from kicad_tooling.hwrepo.evidence import digest
from kicad_tooling.hwrepo.rehearsal_models import (
    CORPUS_INVENTORY_ADAPTER,
    CORPUS_QUEUE_ADAPTER,
    REHEARSAL_RESULT_ADAPTER,
    REHEARSAL_STAGE_RECEIPT_ADAPTER,
    REHEARSAL_SUMMARY_ADAPTER,
    TOOL_REPORT_ADAPTER,
    CorpusFixture,
    CorpusGroup,
    CorpusInventory,
    CorpusQueue,
    ObservedToolStatus,
    RehearsalResult,
    RehearsalStage,
    RehearsalStageName,
    RehearsalStageReceipt,
    RehearsalSummary,
    ToolReport,
)
from kicad_tooling.hwrepo.rehearsal_reporting import (
    NOT_EXERCISED,
)
from kicad_tooling.hwrepo.rehearsal_reporting import (
    save_rehearsal_json as save,
)
from kicad_tooling.hwrepo.rehearsal_reporting import (
    write_rehearsal_report as write_report,
)


def signature(value: JsonValue) -> str:
    return hashlib.sha256(
        json.dumps(value, sort_keys=True, separators=(",", ":"), ensure_ascii=True).encode()
    ).hexdigest()


def verify_group(corpus: Path, group: CorpusGroup) -> list[str]:
    """Check complete inventory before and after runs, without touching the source."""
    inventory: CorpusInventory = CORPUS_INVENTORY_ADAPTER.validate_python(
        json.loads(inside(corpus, group["inventory_path"]).read_text()), strict=True
    )
    payload = (
        inventory["files"] if group["source_kind"] == "generated_actions_artifact" else inventory
    )
    if signature(payload) != group["inventory_sha256"]:
        return ["Inventory identity changed; prepare a new queue"]
    if group["source_kind"] == "git_snapshot" and not inventory.get("inventory_complete"):
        return ["Acquisition incomplete"]
    directory = inside(corpus, group["directory"])
    problems: list[str] = []
    expected = {item["path"] for item in inventory["files"]}
    for item in inventory["files"]:
        try:
            if item.get("kind") == "symlink":
                relative = PurePosixPath(item["path"])
                parent = (
                    directory
                    if relative.parent == PurePosixPath(".")
                    else inside(directory, str(relative.parent))
                )
                path = parent / relative.name
                if not path.is_symlink() or os.readlink(path) != item.get("target"):
                    problems.append(f"Missing/changed symlink: {item['path']}")
                continue
            path = inside(directory, item["path"])
            expected_digest: str | None = item.get("sha256")
            if not isinstance(expected_digest, str):
                problems.append(f"Inventory digest missing: {item['path']}")
            elif not path.is_file() or digest(path) != expected_digest:
                problems.append(f"Missing/changed: {item['path']}")
        except (KeyError, OSError, ValueError) as exc:
            problems.append(str(exc))
    actual: set[str] = set()
    for base, dirs, files in os.walk(directory, followlinks=False):
        links = [name for name in dirs if (Path(base) / name).is_symlink()]
        dirs[:] = [name for name in dirs if name not in links]
        actual.update(
            (Path(base) / name).relative_to(directory).as_posix() for name in [*files, *links]
        )
    problems.extend(f"Uninventoried: {name}" for name in sorted(actual - expected))
    return problems


def environment() -> dict[str, str]:
    return {
        key: value
        for key, value in os.environ.items()
        if key not in {"PYTHONPATH", "PYTHONHOME"} and not key.startswith("GIT_")
    }


def run(
    output: Path,
    name: RehearsalStageName,
    root: Path,
    *args: str,
    timeout: int = 300,
) -> RehearsalStage:
    command = [
        sys.executable,
        "-I",
        "-B",
        "-m",
        "kicad_tooling",
        *args,
        "--root",
        str(root),
        "--format",
        "json",
    ]
    started = time.monotonic()
    try:
        process = subprocess.run(
            command,
            cwd=output,
            env=environment(),
            text=True,
            capture_output=True,
            timeout=timeout,
            check=False,
        )
        stdout, stderr, code = process.stdout, process.stderr, process.returncode
    except subprocess.TimeoutExpired as exc:
        stdout = (exc.stdout or b"").decode(errors="replace")
        stderr = (exc.stderr or b"").decode(errors="replace") + "\nREHEARSAL TIMEOUT"
        code = 124
    (output / f"{name}.stdout.log").write_text(stdout)
    (output / f"{name}.stderr.log").write_text(stderr)
    report: ToolReport = TOOL_REPORT_ADAPTER.validate_python({}, strict=True)
    try:
        report = TOOL_REPORT_ADAPTER.validate_python(json.loads(stdout), strict=True)
        report_status: ObservedToolStatus | None = report.get("status")
        if report_status is None:
            raise TypeError("Expected a structured workflow status")
        error = None
    except (ValueError, TypeError) as exc:
        report, error = TOOL_REPORT_ADAPTER.validate_python({}, strict=True), str(exc)
    result: RehearsalStageReceipt = REHEARSAL_STAGE_RECEIPT_ADAPTER.validate_python(
        {
            "stage": name,
            "command": command,
            "returncode": code,
            "status": report.get("status"),
            "parse_error": error,
            "elapsed_seconds": round(time.monotonic() - started, 3),
            "run_directory": report.get("run_directory"),
            "findings": report.get("findings", []),
        },
        strict=True,
    )
    save(output / f"{name}.json", result)
    return {**result, "report": report}


def copy_template(template: Path, target: Path) -> None:
    shutil.copytree(
        template,
        target,
        symlinks=True,
        ignore=shutil.ignore_patterns(
            ".git",
            "build",
            ".venv",
            "venv",
            "__pycache__",
            "*.pyc",
            ".DS_Store",
            ".ruff_cache",
            ".pytest_cache",
            "*.egg-info",
        ),
    )
    if any((target / "tools").rglob("*.py")) or (target / "kicad_tooling").exists():
        raise ValueError("Use the trimmed template; it must not embed reusable Python tooling")
    git_environment = environment()
    run_git_text(target.parent, "init", str(target), env=git_environment)
    run_git_text(target, "add", "--all", env=git_environment)


def file_identity(root: Path) -> dict[str, str]:
    """Bind actual installed code or copied authored data, including uncommitted changes."""
    result: dict[str, str] = {}
    for directory, children, files in os.walk(root, followlinks=False):
        children[:] = sorted(name for name in children if name not in {".git", "__pycache__"})
        for name in sorted(files):
            path = Path(directory) / name
            if not path.is_symlink() and path.is_file() and path.suffix != ".pyc":
                result[path.relative_to(root).as_posix()] = digest(path)
    return result


def execute_one(
    fixture: CorpusFixture,
    group: CorpusGroup,
    corpus: Path,
    baseline: Path,
    output: Path,
    toolchain: str,
    native: bool = False,
) -> RehearsalResult:
    fixture_id = fixture["id"]
    if not re.fullmatch(r"[a-z0-9][a-z0-9-]*", fixture_id):
        raise ValueError(f"Invalid fixture ID: {fixture_id}")
    receipt = output / fixture_id
    receipt.mkdir()
    project = receipt / "project"
    result: RehearsalResult = {
        "fixture": fixture,
        "source_revision": group["revision"],
        "build_authorized": False,
        "stages": [],
        "status": "RUNNING",
    }
    try:
        copy_template(baseline, project)
        source = inside(inside(corpus, group["directory"]), fixture["relative_path"])
        args = (
            "template",
            "import-project",
            "--source",
            str(source),
            "--project-id",
            fixture_id,
            "--toolchain",
            toolchain,
        )
        preview = run(receipt, "preview", project, *args, "--dry-run")
        result["stages"].append(preview)
        if preview["returncode"] == 0:
            imported = run(receipt, "import", project, *args)
            result["stages"].append(imported)
            if imported["returncode"] == 0:
                copied = imported["report"].get("copied_sha256", {})
                directory: str | None = imported["report"].get("directory")
                if not isinstance(directory, str):
                    raise ValueError("Project import report is missing its directory")
                folder = project / directory / "kicad"
                result["copied_bytes_match"] = bool(copied) and all(
                    digest(inside(folder, name)) == value for name, value in copied.items()
                )
                for name, arguments in (
                    ("diagnose", ("template", "diagnose", "--project-id", fixture_id)),
                    ("verify", ("verify", "--project", fixture_id)),
                ):
                    result["stages"].append(run(receipt, name, project, *arguments))
                if native:
                    stages = [
                        (
                            "native",
                            (
                                "verify",
                                "--project",
                                fixture_id,
                                "--depth",
                                "native",
                                "--runner",
                                "container",
                            ),
                        ),
                        ("parts", ("parts", "--project", fixture_id, "--runner", "container")),
                    ]
                    manifest = json.loads((folder.parent / "project.json").read_text())
                    if manifest.get("kind") in {"pcb", "pcb_only"}:
                        stages.append(
                            ("3d", ("visualize", "--project", fixture_id, "--runner", "container"))
                        )
                    for name, arguments in stages:
                        result["stages"].append(
                            run(receipt, name, project, *arguments, timeout=1800)
                        )
        result["status"] = "RECORDED"
        if (
            any(row["parse_error"] or row["returncode"] not in (0, 1) for row in result["stages"])
            or result.get("copied_bytes_match") is False
        ):
            result["status"] = "RUNNER_ERROR"
    except (KeyError, OSError, ValueError, subprocess.SubprocessError) as exc:
        result.update(status="RUNNER_ERROR", error=f"{type(exc).__name__}: {exc}")
    result = REHEARSAL_RESULT_ADAPTER.validate_python(result, strict=True)
    save(receipt / "result.json", result)
    print(
        f"rehearsal: {fixture_id} {result['status']} "
        + ", ".join(f"{r['stage']}={r['status']}" for r in result["stages"]),
        flush=True,
    )
    return result


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--corpus", type=Path, required=True, help="Prepared queue.json root")
    parser.add_argument("--template-root", type=Path, required=True)
    parser.add_argument("--output", type=Path, required=True, help="Fresh run directory")
    parser.add_argument("--toolchain", default="kicad-10.0.5")
    parser.add_argument("--fixture", action="append", default=[], help="Repeat to select IDs")
    parser.add_argument("--limit", type=int, default=10, help="0 selects all ready entry points")
    parser.add_argument("--jobs", type=int, choices=range(1, 9), default=2)
    parser.add_argument(
        "--native",
        action="store_true",
        help="Also run exact-container checks/plots, parts and PCB 3D; use a small selection",
    )
    args = parser.parse_args()
    corpus, template = args.corpus.resolve(strict=True), args.template_root.resolve(strict=True)
    output = args.output.resolve()
    if args.limit < 0 or output.is_relative_to(corpus):
        parser.error("Use a nonnegative limit and an output outside source snapshots")
    if args.native and args.jobs != 1:
        parser.error("Native rehearsal requires --jobs 1 to bound KiCad resource use")
    queue: CorpusQueue = CORPUS_QUEUE_ADAPTER.validate_python(
        json.loads((corpus / "queue.json").read_text()), strict=True
    )
    fixtures = [
        row
        for row in queue["fixtures"]
        if row["ready"] and (not args.fixture or row["id"] in args.fixture)
    ]
    if set(args.fixture) - {row["id"] for row in fixtures}:
        parser.error("Some requested fixtures are unknown or not ready")
    fixtures = fixtures[: args.limit] if args.limit else fixtures
    if not fixtures:
        parser.error("No ready fixtures selected")
    groups: dict[str, CorpusGroup] = {
        row["id"]: row
        for row in queue["groups"]
        if row["id"] in {fixture["group_id"] for fixture in fixtures}
    }
    output.mkdir(parents=True, exist_ok=False)
    save(
        output / "identity.json",
        {
            "started_utc": datetime.now(UTC).isoformat(),
            "python": sys.version,
            "tooling_version": importlib.metadata.version("kicad-team-tooling"),
            "template_commit": git_output(template, "rev-parse", "HEAD"),
            "driver_sha256": digest(Path(__file__)),
            "queue_sha256": digest(corpus / "queue.json"),
            "installed_package": str(Path(kicad_tooling.__file__).parent),
            "installed_files_sha256": file_identity(Path(kicad_tooling.__file__).parent),
            "scope": "Fresh development rehearsal; no design or release approval",
            "native_requested": args.native,
            "selected": len(fixtures),
            "catalog_counts": queue.get("counts", {}),
        },
    )

    def integrity() -> dict[str, list[str]]:
        with ThreadPoolExecutor(max_workers=args.jobs) as pool:
            return dict(
                zip(
                    groups,
                    pool.map(
                        verify_group,
                        repeat(corpus),
                        groups.values(),
                    ),
                    strict=True,
                )
            )

    print(f"rehearsal: verifying {len(groups)} input groups", flush=True)
    before = integrity()
    save(output / "integrity-before.json", before)
    baseline = output / "baseline"
    copy_template(template, baseline)
    save(output / "template-files-sha256.json", file_identity(baseline))
    initialized = run(
        output, "initialize", baseline, "template", "init", "--project-id", "research-rehearsal"
    )
    if initialized["returncode"]:
        return 2
    results: list[RehearsalResult] = []
    with ThreadPoolExecutor(max_workers=args.jobs) as pool:
        pending = [
            pool.submit(
                execute_one,
                row,
                groups[row["group_id"]],
                corpus,
                baseline,
                output,
                args.toolchain,
                args.native,
            )
            for row in fixtures
            if not before[row["group_id"]]
        ]
        for future in as_completed(pending):
            results.append(future.result())
            save(output / "progress.json", {"completed": len(results), "selected": len(fixtures)})
    after = integrity()
    save(output / "integrity-after.json", after)
    status = (
        "RECORDED"
        if (
            not any(before.values())
            and not any(after.values())
            and all(r["status"] == "RECORDED" for r in results)
        )
        else "INCOMPLETE"
    )
    summary: RehearsalSummary = REHEARSAL_SUMMARY_ADAPTER.validate_python(
        {
            "status": status,
            "completed": len(results),
            "selected": len(fixtures),
            "build_authorized": False,
            "results": sorted(results, key=lambda row: row["fixture"]["id"]),
            "not_exercised": list(NOT_EXERCISED),
        },
        strict=True,
    )
    save(output / "summary.json", summary)
    write_report(output, summary)
    print(f"rehearsal: {status}; receipts {output}", flush=True)
    return 0 if status == "RECORDED" else 1


if __name__ == "__main__":
    raise SystemExit(main())
