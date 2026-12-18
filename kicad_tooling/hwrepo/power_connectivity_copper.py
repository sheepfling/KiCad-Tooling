"""Check direct power rails against native PCB copper components."""

from __future__ import annotations

from .electrical_report_models import ElectricalCheck
from .netlist_contract_models import NetlistContract
from .pcb_connectivity_snapshot import PcbConnectivitySnapshot
from .pcb_pad_union_find import PcbPadUnionFind
from .pcb_return_path_ambiguity import ambiguous_return_components
from .power_connectivity import power_endpoint_issue_checker
from .power_connectivity_models import PowerConnectivityAnalysis, PowerPinEndpointRequirement


def direct_power_copper_requested(spec: object) -> bool:
    """Return whether a configured direct rail requires PCB evidence."""
    return isinstance(spec, PowerConnectivityAnalysis) and any(
        rail.require_pcb_copper for rail in spec.rails
    )


def validate_direct_power_copper_source(spec: object, *, authoritative_pcb: bool) -> None:
    """Reject copper requirements when the project has no authoritative PCB."""
    if direct_power_copper_requested(spec) and not authoritative_pcb:
        raise ValueError("Direct power copper requires an authoritative PCB project")


def direct_power_copper_checks(
    spec: PowerConnectivityAnalysis,
    observed: NetlistContract | None,
    snapshot: PcbConnectivitySnapshot | None,
    *,
    evidence_valid: bool,
) -> tuple[ElectricalCheck, ...]:
    """Require one copper component satisfying all sources and loads of each rail.

    The caller must validate board, toolchain and probe provenance before setting
    evidence_valid. No component terminals or net ties are implicitly joined.
    """
    rails = tuple(rail for rail in spec.rails if rail.require_pcb_copper)
    if not rails:
        return ()
    if observed is None or snapshot is None or not evidence_valid:
        return (
            ElectricalCheck(
                id="power-connectivity-copper/evidence",
                status="NOT_RUN",
                detail="Source-matched native PCB and schematic evidence is required.",
            ),
        )
    schematic_issues = power_endpoint_issue_checker(observed)
    pads = {pad.pad.casefold(): pad for pad in snapshot.pads}
    copper = PcbPadUnionFind(snapshot.pads)

    def roots(endpoint: PowerPinEndpointRequirement, net: str) -> tuple[set[str], str | None, bool]:
        issues = schematic_issues(endpoint, net)
        if issues:
            return set(), f"{endpoint.reference}: {'; '.join(issues)}", False
        selected = [pads.get(pin.casefold()) for pin in endpoint.pins]
        if any(
            pad is None or pad.net != net or pad.footprint != endpoint.footprint or pad.dnp
            for pad in selected
        ):
            return set(), f"{endpoint.reference}: missing, DNP, or mismatched PCB pad", False
        ambiguous = ambiguous_return_components(snapshot, copper, endpoint.pins)
        if ambiguous:
            return set(), f"Ambiguous physical pads: {', '.join(ambiguous)}", True
        groups = {copper.find(pin) for pin in endpoint.pins}
        if len(groups) != 1 or "" in groups:
            return (
                set(),
                f"{endpoint.reference}: required pins occupy separate copper components",
                False,
            )
        return groups, None, False

    checks: list[ElectricalCheck] = []
    for rail in rails:
        requirements: list[set[str]] = []
        labels: list[str] = []
        issues: list[str] = []
        uncertain: list[str] = []
        possible: list[set[str]] = []

        def possible_roots(endpoint: PowerPinEndpointRequirement) -> set[str]:
            roots = {copper.find(pin) for pin in endpoint.pins}
            return roots if len(roots) == 1 and "" not in roots else set()

        for group in rail.source_groups:
            options = [roots(endpoint, rail.net) for endpoint in group.endpoints]
            if group.selection == "any":
                combined = {root for option, _, _ in options for root in option}
                unknown_options = [issue for _, issue, unknown in options if unknown and issue]
                uncertain.extend(unknown_options)
                possible.append(
                    {
                        root
                        for endpoint, (option, _, unknown) in zip(
                            group.endpoints, options, strict=True
                        )
                        for root in (possible_roots(endpoint) if unknown else option)
                    }
                )
                requirements.append(combined)
                labels.append(f"source group {group.id}")
                if not combined:
                    issues.extend(issue for _, issue, _ in options if issue is not None)
            else:
                for endpoint, (groups, issue, unknown) in zip(
                    group.endpoints, options, strict=True
                ):
                    requirements.append(groups)
                    possible.append(possible_roots(endpoint) if unknown else groups)
                    labels.append(endpoint.reference)
                    if issue is not None:
                        issues.append(issue)
                        if unknown:
                            uncertain.append(issue)
        for load in rail.loads:
            for endpoint in load.endpoints:
                groups, issue, unknown = roots(endpoint, rail.net)
                requirements.append(groups)
                possible.append(possible_roots(endpoint) if unknown else groups)
                labels.append(endpoint.reference)
                if issue is not None:
                    issues.append(issue)
                    if unknown:
                        uncertain.append(issue)
        common = requirements[0].copy() if requirements else set[str]()
        for requirement in requirements[1:]:
            common.intersection_update(requirement)
        feasible = possible[0].copy() if possible else set[str]()
        for groups in possible[1:]:
            feasible.intersection_update(groups)
        could_connect = bool(feasible)
        checks.append(
            ElectricalCheck(
                id=f"power-connectivity-copper/{rail.id}",
                status="PASS" if common else "NOT_RUN" if uncertain and could_connect else "FAIL",
                detail=(
                    f"All required sources and loads share native copper on {rail.net}."
                    if common
                    else f"Physical pad evidence is ambiguous on {rail.net}: {'; '.join(uncertain)}."
                    if uncertain and could_connect
                    else f"No single verified copper component on {rail.net} satisfies "
                    f"{', '.join(labels)}. "
                    + ("; ".join(issues) if issues else "Review routing between these endpoints.")
                ),
            )
        )
    return tuple(checks)
