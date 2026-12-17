"""Validate retained DRC constraint evidence against the authored severity policy."""

from collections.abc import Iterable

from .pcb_drc_models import (
    PcbDifferentialPairRuleCoverageReport,
    PcbDifferentialPairRuleMap,
    PcbDrcConstraintCoverage,
    PcbDrcMinMaxRequirement,
    PcbSignalPathRuleCoverageReport,
    PcbSignalPathRuleMap,
)


def drc_severity_policy_matches(
    constraints: Iterable[PcbDrcConstraintCoverage], *, require_explicit_error: bool
) -> bool:
    """Reject credited coverage that lacks the explicitly required error severity."""
    return not require_explicit_error or all(
        item.status != "COVERED" or item.observed_severity == "error" for item in constraints
    )


def pair_coverage_inventory_matches(
    spec: PcbDifferentialPairRuleMap, report: PcbDifferentialPairRuleCoverageReport
) -> bool:
    """Check retained pair identities and authored limits independently of the digest."""
    expected = {item.id: item for item in spec.requirements}
    if len(report.entries) != len(expected) or {item.id for item in report.entries} != set(
        expected
    ):
        return False
    for entry in report.entries:
        item = expected[entry.id]
        if (entry.basis, entry.positive_net, entry.negative_net, entry.pair_selector) != (
            item.basis,
            item.positive_net,
            item.negative_net,
            item.pair_selector,
        ):
            return False
        bounds = {
            "track_width": item.track_width,
            "diff_pair_gap": item.diff_pair_gap,
            "skew": item.skew,
            "diff_pair_uncoupled": item.uncoupled_length,
            "edge_clearance": item.edge_clearance,
        }
        wanted = {
            name: (
                bound.min_nm if isinstance(bound, PcbDrcMinMaxRequirement) else None,
                bound.max_nm,
            )
            for name, bound in bounds.items()
            if bound is not None
        }
        actual = {c.constraint: (c.expected_min_nm, c.expected_max_nm) for c in entry.constraints}
        if len(actual) != len(entry.constraints) or actual != wanted:
            return False
    return True


def signal_path_inventory_matches(
    spec: PcbSignalPathRuleMap, report: PcbSignalPathRuleCoverageReport
) -> bool:
    """Check path and bundle identities and their exact authored limits."""
    paths = {item.id: item for item in spec.paths if item.length or item.edge_clearance}
    bundles = {item.id: item for item in spec.bundles}
    if len(report.entries) != len(paths) + len(bundles):
        return False
    seen: set[str] = set()
    for entry in report.entries:
        if entry.id in seen:
            return False
        seen.add(entry.id)
        if entry.kind == "path":
            path = paths.get(entry.id)
            if path is None or (entry.basis, entry.net, entry.from_pad, entry.to_pad) != (
                path.basis,
                path.net,
                path.from_pad,
                path.to_pad,
            ):
                return False
            wanted = {
                name: (bound.min_nm, bound.max_nm)
                for name, bound in (
                    ("length", path.length),
                    ("edge_clearance", path.edge_clearance),
                )
                if bound is not None
            }
        else:
            bundle = bundles.get(entry.id)
            if bundle is None or (
                entry.basis,
                entry.from_pad_pattern,
                entry.to_pad_pattern,
                entry.path_ids,
            ) != (
                bundle.basis,
                bundle.from_pad_pattern,
                bundle.to_pad_pattern,
                tuple(sorted(bundle.path_ids, key=str.casefold)),
            ):
                return False
            wanted = {"skew": (None, bundle.max_skew.max_nm)}
        actual = {c.constraint: (c.expected_min_nm, c.expected_max_nm) for c in entry.constraints}
        if len(actual) != len(entry.constraints) or actual != wanted:
            return False
    return True
