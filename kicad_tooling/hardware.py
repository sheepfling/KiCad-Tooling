"""Cross-platform typed product policy and deterministic review artifacts."""

from __future__ import annotations

import argparse
import json
import subprocess
from collections.abc import Mapping
from pathlib import Path
from typing import cast

from pydantic import JsonValue

from .hwrepo.cli_output import issue_text
from .hwrepo.contracts import repo_path
from .hwrepo.generation import check_generation, generate, snapshot, verify_snapshot
from .hwrepo.generation_snapshot_models import SnapshotManifest, SnapshotVerification
from .hwrepo.layout import default_project_root
from .hwrepo.product import check
from .hwrepo.selection import ProjectSelector, resolve_project_ids


def _mapping(value: JsonValue) -> dict[str, JsonValue]:
    return cast(dict[str, JsonValue], value) if isinstance(value, dict) else {}


def _items(value: JsonValue) -> tuple[JsonValue, ...]:
    return tuple(cast(list[JsonValue], value)) if isinstance(value, list) else ()


def format_text(command: str, result: Mapping[str, JsonValue], output: Path | None) -> str:
    """Keep product findings and review-only snapshot scope visible in a short view."""
    title = {
        "check": "Hardware policy",
        "generate": "Hardware generation",
        "snapshot": "Hardware snapshot",
        "verify-snapshot": "Hardware snapshot verification",
    }[command]
    status = str(result.get("status", "FAIL"))
    lines = [f"{title}: {status}"]
    if output is not None:
        lines.append(f"Output: {output}")
    products = _items(result.get("products"))
    if products:
        lines.append(f"Products: {', '.join(str(item) for item in products)}")
    open_items = _mapping(result.get("open_items"))
    review = tuple(
        f"{product}: {item}" for product, values in open_items.items() for item in _items(values)
    )
    if review:
        lines.append(f"Open review items: {len(review)}")
        lines.extend(f"  - {item}" for item in review[:3])
    issues = _items(result.get("issues"))
    drift = _items(result.get("generation_drift"))
    if issues or drift:
        lines.append(f"Policy issues: {len(issues)}; generation drift: {len(drift)}")
        findings = tuple(issue_text(item) for item in issues) + tuple(str(item) for item in drift)
        lines.extend(f"  - {item}" for item in findings[:5])
        if len(issues) + len(drift) > 5:
            lines.append("  More findings are available with --format json.")
    generated = _items(result.get("generated"))
    if command == "generate" and status == "PASS":
        lines.append(f"Generated: {len(generated)} file(s)")
        lines.extend(f"  {item}" for item in generated[:5])
        if len(generated) > 5:
            lines.append("  Full inventory: rerun with --format json.")
    if result.get("error"):
        lines.append(f"Error: {result['error']}")
    if result.get("build_authorized") is False:
        lines.append("Build authorized: no")
    if status != "PASS":
        if drift:
            lines.append("Next: Regenerate review views, inspect the drift, and rerun the check.")
        elif issues:
            lines.append("Next: Repair the named policy issues and rerun the check.")
        else:
            lines.append("Next: Repair the named input or tool error and rerun the command.")
        lines.append("Full structured result: rerun with --format json.")
    return "\n".join(lines)


def format_snapshot_text(manifest: SnapshotManifest, output: Path) -> str:
    """Present the captured source inventory without implying later freshness."""
    lines = [
        "Hardware snapshot: PASS",
        f"Output: {output}",
        f"Commit: {manifest.commit}",
        f"Working tree clean: {manifest.working_tree_clean}",
        f"Source paths captured: {len(manifest.sources_sha256)}",
        f"Artifacts: {len(manifest.artifacts_sha256)}",
    ]
    lines.extend(f"  {name}: {status}" for name, status in manifest.checks.items())
    lines.extend(
        (
            "Source freshness: checked during capture; verify-snapshot does not recheck sources.",
            "Full source hashes: rerun with --format json.",
            "Build authorized: no",
        )
    )
    return "\n".join(lines)


def format_snapshot_verification_text(verification: SnapshotVerification, output: Path) -> str:
    """Explain the narrow artifact-only result of retained snapshot verification."""
    return "\n".join(
        (
            f"Hardware snapshot verification: {verification.status}",
            f"Output: {output}",
            f"Verified artifacts: {verification.artifacts}",
            "Scope: artifact integrity only (retained artifact bytes and inventory).",
            "Source freshness is not checked by this command.",
            "Manifest authenticity is not checked.",
            "Build authorized: no",
        )
    )


def generation_output(root: Path, requested: Path) -> Path:
    """Create a fresh projection destination, keeping in-checkout outputs under build/."""
    output = requested.absolute()
    if output.is_relative_to(root) and output != root:
        output = repo_path(root, output.relative_to(root).as_posix())
    else:
        output = output.resolve()
    if output == root or (
        output.is_relative_to(root)
        and (not output.is_relative_to(root / "build") or output == root / "build")
    ):
        raise ValueError("In-repository generation output must be a new directory below build/")
    if output.exists():
        raise FileExistsError(f"Refusing to overwrite generated review output: {output}")
    output.mkdir(parents=True, exist_ok=False)
    return output


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("command", choices=("check", "generate", "snapshot", "verify-snapshot"))
    parser.add_argument("--root", type=Path, default=default_project_root())
    parser.add_argument(
        "--release",
        action="store_true",
        help="Fail closed: build/release authorization is not implemented",
    )
    parser.add_argument(
        "--output", type=Path, help="New directory for generation or a review snapshot"
    )
    parser.add_argument(
        "--project",
        action="append",
        dest="projects",
        help="Generate views for this project; may be repeated",
    )
    parser.add_argument(
        "--product",
        action="append",
        dest="products",
        help="Generate views for an indexed product's projects; may be repeated",
    )
    parser.add_argument(
        "--tag",
        action="append",
        dest="tags",
        help="Generate views for projects with this tag; may be repeated",
    )
    parser.add_argument(
        "--exclude-tag",
        action="append",
        dest="excluded_tags",
        help="Exclude tagged projects after inclusion selection; may be repeated",
    )
    parser.add_argument(
        "--format", choices=("json", "text"), default="json", help="Output format (default: json)"
    )
    args = parser.parse_args()
    root = args.root.resolve()
    text_result: str | None = None
    selector = ProjectSelector(
        project_ids=tuple(args.projects or ()),
        product_ids=tuple(args.products or ()),
        tags=tuple(args.tags or ()),
        excluded_tags=tuple(args.excluded_tags or ()),
    )
    if selector.active and args.command != "generate":
        parser.error("Project/product/tag selectors are only valid with generate")
    result: dict[str, JsonValue]
    try:
        if args.release and args.command != "check":
            parser.error("--release is only valid with check")
        if args.command == "check":
            policy = check(root, args.release)
            result = cast(dict[str, JsonValue], policy.model_dump(mode="json"))
            if policy.status == "PASS":
                generation_drift = check_generation(root)
                result["generation_drift"] = list(generation_drift)
                if generation_drift:
                    result["status"] = "FAIL"
        elif args.command == "generate":
            selected = resolve_project_ids(root, selector) if selector.active else None
            output = None if args.output is None else generation_output(root, args.output)
            result = {
                "status": "PASS",
                "generated": list(generate(root, output=output, selected_project_ids=selected)),
                "build_authorized": False,
            }
            if output is not None:
                result["output"] = str(output)
        elif args.command == "snapshot":
            if args.output is None:
                parser.error("snapshot requires --output")
            manifest = snapshot(root, args.output)
            result = {
                "status": "PASS",
                "manifest": cast(
                    dict[str, JsonValue],
                    manifest.model_dump(mode="json"),
                ),
            }
            text_result = format_snapshot_text(manifest, args.output)
        else:
            if args.output is None:
                parser.error("verify-snapshot requires --output")
            verification = verify_snapshot(args.output.resolve())
            result = cast(
                dict[str, JsonValue],
                verification.model_dump(mode="json"),
            )
            text_result = format_snapshot_verification_text(verification, args.output)
    except (OSError, ValueError, KeyError, TypeError, subprocess.SubprocessError) as exc:
        result = {"status": "FAIL", "error": str(exc), "build_authorized": False}

    print(
        json.dumps(result, indent=2)
        if args.format == "json"
        else text_result or format_text(args.command, result, args.output)
    )
    return 0 if result["status"] == "PASS" else 1


if __name__ == "__main__":
    raise SystemExit(main())
