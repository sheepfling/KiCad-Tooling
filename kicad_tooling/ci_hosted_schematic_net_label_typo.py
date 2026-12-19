"""Run pinned native net-label typo fault and control fixtures."""

from pathlib import Path

from .ci_hosted_connector_return_context import (
    ConnectorReturnLog,
    prepare_connector_return_fixture_context,
)
from .ci_hosted_connector_return_receipts import emit_connector_return_receipts

TYPO_CASES = ("net-label-typo-fault", "net-label-typo-control")


def schematic_net_label_typo_fixture_lane(
    root: Path, *, project: str, image: str, log: ConnectorReturnLog
) -> None:
    context = prepare_connector_return_fixture_context(
        root,
        project,
        image,
        log,
        case_names=TYPO_CASES,
        stage_prefix="net-label-typo-fixture",
        rule_overrides_by_case={case: ("schematic.net_label_typo",) for case in TYPO_CASES},
    )
    for case, count in zip(TYPO_CASES, (1, 0), strict=True):
        for run in ("first", "repeat"):
            findings = [
                f
                for f in context.reports[case, run].findings
                if f.rule_id == "schematic.net_label_typo"
            ]
            if len(findings) != count:
                raise ValueError(
                    f"Native {case} expected {count} typo findings, got {len(findings)}"
                )
    emit_connector_return_receipts(context, {})
