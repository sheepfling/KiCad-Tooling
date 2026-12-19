"""Check named singleton net evidence in repeated native exports."""

from .ci_hosted_connector_return_context import ConnectorReturnFixtureContext

NAMED_SINGLE_PIN_CASES = (
    "named-single-pin-fault",
    "named-single-pin-control",
    "named-single-pin-generated",
)


def verify_named_single_pin_cases(ctx: ConnectorReturnFixtureContext) -> None:
    cases: tuple[tuple[str, set[str]], ...] = (
        (NAMED_SINGLE_PIN_CASES[0], {"DATA", "OTHER"}),
        (NAMED_SINGLE_PIN_CASES[1], set()),
        (NAMED_SINGLE_PIN_CASES[2], set()),
    )
    for case, expected in cases:
        for run in ("first", "repeat"):
            report = ctx.reports[case, run]
            findings = [
                item for item in report.findings if item.rule_id == "schematic.named_single_pin_net"
            ]
            actual = {item.evidence["net"][0].removeprefix("/") for item in findings}
            if actual != expected:
                raise ValueError(f"Native {case} singleton evidence differs: {actual}")
