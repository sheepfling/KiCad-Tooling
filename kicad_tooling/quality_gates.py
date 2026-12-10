"""Browse the pinned Alphus rule catalog with KiCad Tooling consumer policy."""

from __future__ import annotations

import argparse
import sys
from pathlib import Path

from kicad_tooling.hwrepo.quality_gate_catalog import (
    QualityGateCatalogError,
    filter_quality_gates,
    load_quality_gate_catalog,
)
from kicad_tooling.hwrepo.quality_gate_catalog_models import QualityGateCatalog, QualityGateEntry


def _profile_text(entry: QualityGateEntry) -> str:
    assignments = entry.profile_assignments
    if not assignments:
        return "unconfigured"
    return "; ".join(
        f"{item.profile} [{item.rollout}; CI {item.ci_enforcement}]" for item in assignments
    )


def _text_report(catalog: QualityGateCatalog, rows: tuple[QualityGateEntry, ...]) -> str:
    lines = [
        (
            f"Alphus public rules: {catalog.total_gate_count}; "
            f"configured here: {catalog.configured_gate_count}; shown: {len(rows)}"
        ),
        "Configured means present in a consumer profile; CI enforcement is shown separately.",
        (
            "Public morphology for library, claim, and evidence categories is not exposed; "
            "domain tags are advisory."
        ),
        (
            "Base source inventory: "
            + ", ".join(catalog.file_scope.include)
            + (
                "; excludes: " + ", ".join(catalog.file_scope.exclude)
                if catalog.file_scope.exclude
                else ""
            )
        ),
        "selector | policy section | applies to | advisory domains | plugin | consumer profile",
    ]
    for row in rows:
        applies_to = ", ".join(row.applies_to) or "—"
        domains = ", ".join(row.domains_advisory) or "—"
        plugin = "built-in" if row.plugin is None else row.plugin
        lines.append(
            f"{row.selector} | {row.policy_section} | {applies_to} | {domains} | {plugin} | {_profile_text(row)}"
        )
    return "\n".join(lines)


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument(
        "--root",
        type=Path,
        default=Path.cwd(),
        help="Repository root containing quality-gates.toml (defaults to the current directory)",
    )
    parser.add_argument("--format", choices=("text", "json"), default="text")
    parser.add_argument("--selector", help="Exact Alphus selector")
    parser.add_argument(
        "--applies-to", help="Exact public applicability token, such as language or format"
    )
    parser.add_argument("--domain", help="Exact advisory Alphus domain tag")
    parser.add_argument("--plugin", help="Exact public plugin name, or 'built-in'")
    parser.add_argument(
        "--policy-section",
        "--category",
        dest="policy_section",
        help="Exact public policy section",
    )
    parser.add_argument("--profile", help="Exact configured consumer profile")
    parser.add_argument(
        "--rollout", choices=("mainline", "provisional", "advisory", "not_specified")
    )
    parser.add_argument("--ci-enforcement", choices=("blocking", "informational", "not_in_ci"))
    args = parser.parse_args()
    try:
        catalog = load_quality_gate_catalog(args.root)
    except QualityGateCatalogError as exc:
        parser.error(str(exc))
    rows = filter_quality_gates(
        catalog,
        selector=args.selector,
        applies_to=args.applies_to,
        domain=args.domain,
        plugin=args.plugin,
        policy_section=args.policy_section,
        profile=args.profile,
        rollout=args.rollout,
        ci_enforcement=args.ci_enforcement,
    )
    if args.format == "json":
        selected = catalog.model_copy(update={"gates": rows, "selected_gate_count": len(rows)})
        print(selected.model_dump_json(indent=2))
    else:
        print(_text_report(catalog, rows))
    return 0


if __name__ == "__main__":
    sys.exit(main())
