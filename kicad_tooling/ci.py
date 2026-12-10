"""One portable local/CI entry point. Static checks do not replace actual KiCad runs."""

from __future__ import annotations

import argparse
from collections.abc import Sequence
from pathlib import Path

from .ci_matrix import build_matrix
from .hwrepo.cli_output import summary
from .hwrepo.command_evidence_models import CommandEvidence
from .hwrepo.contracts import read_model, repo_path, write_model
from .hwrepo.layout import default_project_root
from .hwrepo.pipeline_journal import PipelineJournal
from .hwrepo.portable_pipeline import run_portable_pipeline
from .hwrepo.project_static_pipeline_models import (
    ProjectStaticPipelineReport,
    ProjectStaticPipelineRequest,
)
from .hwrepo.release_contract_models import ReleaseManifest
from .hwrepo.repository_static_pipeline import run_command as _run_command
from .hwrepo.selection import ProjectSelector, resolve_project_ids
from .hwrepo.sharding import shard_projects
from .hwrepo.static_pipeline_models import RepositoryStaticPipelineRequest, StaticPipelineReport
from .metrics import format_metrics


def run_command(root: Path, *argv: str) -> CommandEvidence:
    """Compatibility adapter for recorded portable quality-tool commands."""
    return _run_command(root, *argv)


def project_static_pipeline(
    root: Path,
    selected: tuple[str, ...],
    workers: int = 1,
    journal: PipelineJournal | None = None,
) -> ProjectStaticPipelineReport:
    """Compatibility adapter for the typed selected-project service."""
    return run_portable_pipeline(
        root,
        ProjectStaticPipelineRequest(project_ids=selected, workers=workers),
        journal,
    )


def static_pipeline(
    root: Path,
    selected: Sequence[str] | None,
    workers: int = 1,
    journal: PipelineJournal | None = None,
) -> StaticPipelineReport | ProjectStaticPipelineReport:
    """Compatibility adapter for the shared typed operation and both scopes."""
    request = (
        RepositoryStaticPipelineRequest(workers=workers)
        if selected is None
        else ProjectStaticPipelineRequest(project_ids=tuple(selected), workers=workers)
    )
    return run_portable_pipeline(root, request, journal)


def positive_worker_count(value: str) -> int:
    try:
        workers = int(value)
    except ValueError as exc:
        raise argparse.ArgumentTypeError("--jobs must be a positive integer") from exc
    if not 1 <= workers <= 32:
        raise argparse.ArgumentTypeError("--jobs must be between 1 and 32")
    return workers


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument(
        "--project",
        action="append",
        help=(
            "Run the fast local lane for one project; checks its dependencies and "
            "dependent products, not unrelated historical projects"
        ),
    )
    parser.add_argument(
        "--tag",
        action="append",
        dest="tags",
        help="Select projects with any matching metadata tag; may be repeated",
    )
    parser.add_argument(
        "--product",
        action="append",
        dest="products",
        help="Select every project in an indexed product; may be repeated",
    )
    parser.add_argument(
        "--exclude-tag",
        action="append",
        dest="excluded_tags",
        help="Remove projects with this metadata tag after selection; may be repeated",
    )
    parser.add_argument(
        "--root",
        type=Path,
        default=default_project_root(),
        help="Repository root; defaults to the current working directory",
    )
    mode = parser.add_mutually_exclusive_group()
    mode.add_argument(
        "--electrical", action="store_true", help="Run configured electrical analyses."
    )
    mode.add_argument("--matrix", action="store_true", help="Print the declared KiCad matrix.")
    mode.add_argument(
        "--kicad", action="store_true", help="Execute one or more pinned KiCad checks."
    )
    mode.add_argument(
        "--fault-probes", action="store_true", help="Run disposable KiCad negative probes."
    )
    mode.add_argument(
        "--release", action="store_true", help="Validate one typed release candidate."
    )
    mode.add_argument(
        "--metrics", action="store_true", help="Report current policy and deviation metrics."
    )
    parser.add_argument("--cli", default="kicad-cli")
    parser.add_argument("--ngspice", default="ngspice")
    parser.add_argument("--shard", help="One-based project shard INDEX/COUNT; partial focused lane")
    parser.add_argument(
        "--jobs",
        type=positive_worker_count,
        default=1,
        help="Maximum concurrent project/product Python suites (default: 1)",
    )
    parser.add_argument(
        "--format",
        choices=("json", "text"),
        default="json",
        help="Machine JSON (default) or a concise human summary",
    )
    parser.add_argument(
        "--output", type=Path, help="New evidence directory, required by KiCad modes."
    )
    parser.add_argument(
        "--manifest",
        help="Repository-relative typed release manifest, required by --release and optional for --metrics.",
    )
    args = parser.parse_args()
    root = args.root.resolve()
    selector = ProjectSelector(
        project_ids=tuple(args.project or ()),
        tags=tuple(args.tags or ()),
        excluded_tags=tuple(args.excluded_tags or ()),
        product_ids=tuple(args.products or ()),
    )
    try:
        selected = resolve_project_ids(root, selector) if selector.active else None
        if args.shard is not None:
            selected = shard_projects(
                selected if selected is not None else resolve_project_ids(root, ProjectSelector()),
                args.shard,
            )
    except (OSError, ValueError) as exc:
        parser.error(str(exc))
    if args.shard is not None and (
        args.electrical or args.fault_probes or args.release or args.metrics
    ):
        parser.error("--shard is for portable or native project lanes")
    if args.electrical:
        from .hwrepo.electrical_runner import analyze_scope

        if args.output is not None:
            parser.error("--electrical manages fresh per-project receipts; omit --output")
        suite = analyze_scope(root, selector, cli=args.cli, ngspice=args.ngspice)
        print(
            summary("Electrical suite", suite)
            if args.format == "text"
            else suite.model_dump_json(indent=2)
        )
        return 0 if suite.status == "PASS" else 1
    if args.matrix:
        matrix = build_matrix(root, selected)
        # GitHub Actions consumes this mode through a one-line GITHUB_OUTPUT value.
        if args.format == "text":
            print("KiCad matrix: " + str(len(matrix.include)) + " project(s)")
            for entry in matrix.include:
                print(f"  {entry.project}: KiCad {entry.kicad_version}")
        else:
            print(matrix.model_dump_json())
        return 0
    if args.kicad:
        if args.output is None:
            parser.error("--kicad requires a new --output directory")
        from .hwrepo.native_project_check import run_native_project_check
        from .hwrepo.native_project_check_models import NativeProjectCheckRequest

        kicad = run_native_project_check(
            root,
            NativeProjectCheckRequest(
                output=args.output.resolve(),
                cli=args.cli,
                project_ids=selected,
            ),
        )
        print(
            summary("Native KiCad check", kicad) + f"\nOutput: {args.output.resolve()}"
            if args.format == "text"
            else kicad.model_dump_json(indent=2)
        )
        return 0 if kicad.status == "PASS" else 1
    if args.fault_probes:
        if selected is not None:
            parser.error("--fault-probes does not support project selectors")
        if args.output is None:
            parser.error("--fault-probes requires a new --output directory")
        from .fault_probe import probe

        fault_probes = probe(root, args.output.resolve())
        print(
            summary("KiCad fault probes", fault_probes) + f"\nOutput: {args.output.resolve()}"
            if args.format == "text"
            else fault_probes.model_dump_json(indent=2)
        )
        return 0 if fault_probes.status == "PASS" else 1
    if args.release:
        if selected is not None:
            parser.error("--release does not support project selectors")
        if args.manifest is None:
            parser.error("--release requires --manifest")
        from .hwrepo.release import check as release_check

        try:
            manifest = read_model(repo_path(root, args.manifest), ReleaseManifest)
        except (OSError, ValueError) as exc:
            parser.error(str(exc))
        release = release_check(root, manifest)
        print(
            summary("Release check", release)
            if args.format == "text"
            else release.model_dump_json(indent=2)
        )
        return 0 if release.status == "PASS" else 1
    if args.metrics:
        if selected is not None:
            parser.error("--metrics does not support project selectors")
        from .hwrepo.metrics import collect

        try:
            deviations = (
                ()
                if args.manifest is None
                else read_model(repo_path(root, args.manifest), ReleaseManifest).deviations
            )
        except (OSError, ValueError) as exc:
            parser.error(str(exc))
        metrics = collect(root, deviations)
        if args.format == "text":
            print(format_metrics(metrics))
        else:
            print(metrics.model_dump_json(indent=2))
        return 0
    journal = PipelineJournal(
        args.output,
        "full" if selected is None else "focused",
        () if selected is None else selected,
        args.jobs,
    )
    try:
        static = static_pipeline(
            root, None if selected is None else list(selected), workers=args.jobs, journal=journal
        )
        if args.output is not None:
            write_model(args.output / "portable.json", static)
        journal.finish(static.status)
    except BaseException:
        journal.finish("ERROR")
        raise
    print(
        summary("Portable check", static)
        if args.format == "text"
        else static.model_dump_json(indent=2)
    )
    return 0 if static.status == "PASS" else 1


if __name__ == "__main__":
    raise SystemExit(main())
