"""Run the source-bound native lane for component shield-pin lint."""

from __future__ import annotations

from pathlib import Path

from .ci_hosted_component_unconnected_shield_pin import (
    COMPONENT_UNCONNECTED_SHIELD_PIN_CASES,
    verify_component_unconnected_shield_pin_cases,
)
from .ci_hosted_connector_return_context import (
    ConnectorReturnLog,
    prepare_connector_return_fixture_context,
)
from .ci_hosted_connector_return_receipts import emit_connector_return_receipts


def component_unconnected_shield_pin_fixture_lane(
    root: Path, *, project: str, image: str, log: ConnectorReturnLog
) -> None:
    """Export, repeat, lint, and record the fault and control fixtures."""
    context = prepare_connector_return_fixture_context(
        root,
        project=project,
        image=image,
        log=log,
        case_names=COMPONENT_UNCONNECTED_SHIELD_PIN_CASES,
        stage_prefix="component-shield-pin-fixture",
    )
    verify_component_unconnected_shield_pin_cases(context)
    emit_connector_return_receipts(context, {})
