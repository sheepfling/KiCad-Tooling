"""Verify exact native exports for synthetic net-name collision fixtures."""

from .ci_hosted_connector_return_context import ConnectorReturnFixtureContext

NET_NAME_COLLISION_CASES = ("net-name-collision-fault", "net-name-collision-control")


def verify_net_name_collision_cases(ctx: ConnectorReturnFixtureContext) -> None:
    """Require distinct native names and the expected review in both runs."""
    for case, expected_names, expected_rules in (
        (
            NET_NAME_COLLISION_CASES[0],
            {"DATA_A", "data_a"},
            {"schematic.net_name_spelling_collision"},
        ),
        (NET_NAME_COLLISION_CASES[1], {"DATA_A", "OTHER"}, set[str]()),
    ):
        for run in ("first", "repeat"):
            observed = ctx.observed_contracts[case, run]
            report = ctx.reports[case, run]
            if (
                set(observed.nets) != expected_names
                or {
                    f.rule_id
                    for f in report.findings
                    if f.rule_id == "schematic.net_name_spelling_collision"
                }
                != expected_rules
            ):
                raise ValueError(
                    f"Native net-name fixture {case} lost expected evidence: "
                    f"nets={sorted(observed.nets)}, rules={[f.rule_id for f in report.findings]}"
                )
