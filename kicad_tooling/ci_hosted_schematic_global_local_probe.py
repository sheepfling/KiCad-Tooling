"""Native export probe for local and global label naming."""

from pathlib import Path

from .ci_hosted_connector_return_context import (
    ConnectorReturnLog,
    prepare_connector_return_fixture_context,
)


def global_local_probe(
    root: Path, *, project: str, image: str, log: ConnectorReturnLog
) -> dict[str, tuple[str, ...]]:
    context = prepare_connector_return_fixture_context(
        root,
        project,
        image,
        log,
        case_names=("global-local-name-fault", "global-local-name-control"),
        stage_prefix="global-local-name-probe",
    )
    return {
        case: tuple(sorted(context.observed_contracts[case, "first"].nets))
        for case in context.cases
    }
