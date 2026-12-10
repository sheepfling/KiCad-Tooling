"""Persist and summarize source-bound corpus rehearsal receipts."""

from __future__ import annotations

import json
from collections import Counter
from pathlib import Path

from pydantic import JsonValue

from .rehearsal_models import RehearsalSummary

NOT_EXERCISED = (
    "transient_and_frequency_simulations",
    "reviewed_part_selection",
    "cad_download_and_import",
    "release_revision_package_and_restore",
)


def save_rehearsal_json(path: Path, value: JsonValue) -> None:
    path.write_text(json.dumps(value, indent=2) + "\n", encoding="utf-8")


def write_rehearsal_report(output: Path, summary: RehearsalSummary) -> None:
    counts = Counter(
        (stage["stage"], stage["status"])
        for result in summary["results"]
        for stage in result["stages"]
    )
    lines = [
        "# Corpus rehearsal",
        "",
        f"Run state: **{summary['status']}**.",
        "",
        f"Recorded {summary['completed']} of {summary['selected']} selected entry points.",
        "RECORDED means the attempts have receipts; it does not mean the designs passed.",
        "This rehearsal does not authorize manufacturing or purchasing.",
        "",
        "## Stage outcomes",
        "",
        "| Stage | Result | Count |",
        "| :--- | :--- | ---: |",
    ]
    for (stage, status), count in sorted(counts.items()):
        lines.append(f"| {stage} | {status} | {count} |")
    lines += [
        "",
        "## Coverage still needed",
        "",
        "These lifecycle stages are NOT_RUN by this corpus driver, including with --native:",
        "",
    ]
    lines.extend(f"- {name}" for name in NOT_EXERCISED)
    lines += [
        "",
        "Grounding and static budgets are checked only when authored requirements exist.",
        "A parts checklist is not a completed purchasing BOM or an approved substitution.",
        "Use the separate quality-gate rehearsal and record engineering review gaps.",
        "",
        "## Per-project evidence",
        "",
        "Each linked receipt contains exact commands, JSON stdout, stderr and timings.",
        "Read integrity-before.json and integrity-after.json for source preservation.",
        "",
        "| Fixture | Repository | Stages |",
        "| :--- | :--- | :--- |",
    ]
    for result in summary["results"]:
        fixture = result["fixture"]
        states = "; ".join(f"{stage['stage']}: {stage['status']}" for stage in result["stages"])
        repository = fixture["repository"].replace("|", "&#124;")
        lines.append(
            f"| [{fixture['id']}]({fixture['id']}/result.json) | {repository} | {states} |"
        )
    (output / "REPORT.md").write_text("\n".join(lines) + "\n", encoding="utf-8")
