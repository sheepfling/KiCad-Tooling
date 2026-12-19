"""Run the native net-name collision regression lane."""

from pathlib import Path

from .ci_hosted_connector_return_context import (
    ConnectorReturnLog,
    prepare_connector_return_fixture_context,
)
from .ci_hosted_connector_return_receipts import emit_connector_return_receipts
from .ci_hosted_schematic_net_name_collision import (
    NET_NAME_COLLISION_CASES,
    verify_net_name_collision_cases,
)


def schematic_net_name_collision_fixture_lane(
    root: Path, *, project: str, image: str, log: ConnectorReturnLog
) -> None:
    context = prepare_connector_return_fixture_context(
        root,
        project,
        image,
        log,
        case_names=NET_NAME_COLLISION_CASES,
        stage_prefix="net-name-collision-fixture",
    )
    verify_net_name_collision_cases(context)
    emit_connector_return_receipts(context, {})
