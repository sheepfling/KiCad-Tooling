"""Run the exact-version native repeated supply-pin fixture lane."""

from __future__ import annotations

from pathlib import Path

from .ci_hosted_component_repeated_supply_pin import (
    REPEATED_SUPPLY_PIN_CASES,
    RULE_ID,
    verify_repeated_supply_pin_cases,
)
from .ci_hosted_connector_return_context import (
    ConnectorReturnLog,
    prepare_connector_return_fixture_context,
)
from .ci_hosted_connector_return_receipts import emit_connector_return_receipts


def repeated_supply_pin_fixture_lane(
    root: Path, *, project: str, image: str, log: ConnectorReturnLog
) -> None:
    """Export only the split same-function fault and shared-net control twice."""
    context = prepare_connector_return_fixture_context(
        root,
        project=project,
        image=image,
        log=log,
        case_names=REPEATED_SUPPLY_PIN_CASES,
        stage_prefix="repeated-supply-pin-fixture",
        rule_overrides_by_case={case: (RULE_ID,) for case in REPEATED_SUPPLY_PIN_CASES},
    )
    verify_repeated_supply_pin_cases(context)
    emit_connector_return_receipts(context, {})
