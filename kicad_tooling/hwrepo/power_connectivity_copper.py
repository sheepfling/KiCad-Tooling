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

    def roots(endpoint: PowerPinEndpointRequirement, net: str) -> set[str]:
        if schematic_issues(endpoint, net):
            return set()
        selected = [pads.get(pin.casefold()) for pin in endpoint.pins]
        if any(
            pad is None or pad.net != net or pad.footprint != endpoint.footprint or pad.dnp
            for pad in selected
        ):
            return set()
        if ambiguous_return_components(snapshot, copper, endpoint.pins):
            return set()
        groups = {copper.find(pin) for pin in endpoint.pins}
        return groups if len(groups) == 1 and "" not in groups else set()

    checks: list[ElectricalCheck] = []
    for rail in rails:
        requirements: list[set[str]] = []
        for group in rail.source_groups:
            options = [roots(endpoint, rail.net) for endpoint in group.endpoints]
            if group.selection == "any":
                requirements.append({root for option in options for root in option})
            else:
                requirements.extend(options)
        for load in rail.loads:
            requirements.extend(roots(endpoint, rail.net) for endpoint in load.endpoints)
        common = requirements[0].copy() if requirements else set[str]()
        for requirement in requirements[1:]:
            common.intersection_update(requirement)
        checks.append(
            ElectricalCheck(
                id=f"power-connectivity-copper/{rail.id}",
                status="PASS" if common else "FAIL",
                detail=(
                    f"All required sources and loads share native copper on {rail.net}."
                    if common
                    else f"No single verified copper component on {rail.net} satisfies all source groups and loads; "
                    "review fitted footprints, pin assignments, stacked pads and routing."
                ),
            )
        )
    return tuple(checks)
