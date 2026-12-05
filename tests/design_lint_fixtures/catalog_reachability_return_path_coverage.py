"""Source-bound return-contract configuration rule reachability inputs."""

from __future__ import annotations

from kicad_tooling.hwrepo.design_lint_return_path_coverage_models import (
    PcbReturnPathCoverageConfiguration,
)
from kicad_tooling.hwrepo.design_lint_returns_pcb_contract import (
    connector_return_path_configuration_candidates,
)
from tests.design_lint_fixtures.connector_coverage import db9_return_coverage
from tests.design_lint_fixtures.connector_return_cases import return_case_contracts


def return_path_configuration_rule_ids() -> frozenset[str]:
    """Reach the missing PCB return contract prompt with a complete DB9 map."""
    observed = return_case_contracts()["four-db9-fault"]
    configuration = PcbReturnPathCoverageConfiguration(
        status="missing",
        native_netlist_sha256="a" * 64,
    )
    return frozenset(
        item.rule_id
        for item in connector_return_path_configuration_candidates(
            observed,
            configuration,
            db9_return_coverage(observed),
        )
    )
