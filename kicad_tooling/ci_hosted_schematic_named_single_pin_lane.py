"""Run pinned native named-single-pin fault and control fixtures."""

from pathlib import Path

from .ci_hosted_connector_return_context import (
    ConnectorReturnLog,
    prepare_connector_return_fixture_context,
)
from .ci_hosted_connector_return_receipts import emit_connector_return_receipts
from .ci_hosted_schematic_named_single_pin import (
    NAMED_SINGLE_PIN_CASES,
    verify_named_single_pin_cases,
)


def schematic_named_single_pin_fixture_lane(
    root: Path, *, project: str, image: str, log: ConnectorReturnLog
) -> None:
    context = prepare_connector_return_fixture_context(
        root,
        project,
        image,
        log,
        case_names=NAMED_SINGLE_PIN_CASES,
        stage_prefix="named-single-pin-fixture",
        rule_overrides_by_case={
            case: ("schematic.named_single_pin_net",) for case in NAMED_SINGLE_PIN_CASES
        },
    )
    verify_named_single_pin_cases(context)
    emit_connector_return_receipts(context, {})
