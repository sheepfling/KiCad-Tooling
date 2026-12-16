"""Reachability for source-matched connector and decoupling reviews."""

import tests.design_lint_fixtures as _tests_design_lint_fixtures
import tests.design_lint_fixtures.ic_decoupling as _ic_decoupling_fixtures
from kicad_tooling.hwrepo.connector_mapped_return_domains_shared import (
    shared_return_domain_candidates,
)
from kicad_tooling.hwrepo.design_lint import evaluate


def reviewed_domain_rule_ids() -> set[str]:
    emitted: set[str] = set()
    from kicad_tooling.hwrepo.design_lint_policy_models import DesignLintPolicy
    from tests.design_lint_fixtures.connector_return_domain_sharing import return_domain_fixture
    from tests.design_lint_fixtures.ic_decoupling_coverage import ic_decoupling_supply_netlist

    observed, coverage = return_domain_fixture()
    emitted.update(item.rule_id for item in shared_return_domain_candidates(observed, coverage))
    power_report = evaluate(
        "synthetic",
        _tests_design_lint_fixtures.coach(ic_decoupling_supply_netlist()),
        DesignLintPolicy(ic_decoupling_map=_ic_decoupling_fixtures.ic_decoupling_map()),
    )
    emitted.update(item.rule_id for item in power_report.findings)
    from tests.design_lint_fixtures.connector_mapped_signal_sharing import (
        signal_sharing_coverage,
        signal_sharing_netlist,
        signal_sharing_report,
    )

    shared_source = signal_sharing_netlist()
    shared_report, _ = signal_sharing_report(
        shared_source,
        coverage=signal_sharing_coverage(
            shared_source, signal_names=("SUPPLY", "RETURN"), roles=("supply", "return")
        ),
    )
    emitted.update(item.rule_id for item in shared_report.findings)
    return emitted
