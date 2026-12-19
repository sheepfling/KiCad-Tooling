"""Check authored test-access targets against native PCB copper."""

from __future__ import annotations

from .casefold_mapping_lookup import casefolded_unique_index
from .electrical_report_models import ElectricalCheck
from .native_pin_evidence import exact_native_pin_assignments
from .native_pin_identity import native_pin_key
from .netlist_contract_models import NetlistContract
from .pcb_connectivity_snapshot import PcbConnectivitySnapshot
from .pcb_pad_union_find import PcbPadUnionFind
from .pcb_return_path_ambiguity import ambiguous_return_components
from .pcb_test_access_models import TestAccessAnalysis


def test_access_copper_requested(spec: TestAccessAnalysis) -> bool:
    """Return whether any endpoint has an independently authored copper target."""
    return any(
        endpoint.copper_target is not None
        for decision in spec.decisions
        if decision.mode == "required"
        for endpoint in decision.endpoints
    )


def test_access_copper_checks(
    spec: TestAccessAnalysis,
    observed: NetlistContract | None,
    snapshot: PcbConnectivitySnapshot | None,
    *,
    evidence_valid: bool,
) -> tuple[ElectricalCheck, ...]:
    """Require a fitted target and access pad on the same verified copper component."""
    if not test_access_copper_requested(spec):
        return ()
    if observed is None or snapshot is None or not evidence_valid:
        return (
            ElectricalCheck(
                id="test-access/pcb-copper/evidence",
                status="NOT_RUN",
                detail="Current source-bound schematic and native PCB evidence is required.",
            ),
        )
    assignments = exact_native_pin_assignments(observed)
    components = casefolded_unique_index(observed.components)
    symbols = casefolded_unique_index(observed.component_symbols)
    dnp = {key.casefold() for key in observed.dnp_components}
    pads = {native_pin_key(item.pad): item for item in snapshot.pads}
    copper = PcbPadUnionFind(snapshot.pads)
    checks: list[ElectricalCheck] = []
    for decision in spec.decisions:
        if decision.mode != "required":
            continue
        results: list[tuple[str, str]] = []
        for endpoint in decision.endpoints:
            target = endpoint.copper_target
            if target is None:
                continue
            target_component = components.get(target.pin.rsplit(".", 1)[0].casefold())
            source_pad = pads.get(native_pin_key(endpoint.pin))
            target_pad = pads.get(native_pin_key(target.pin))
            if (
                assignments.get(native_pin_key(endpoint.pin)) != decision.net
                or assignments.get(native_pin_key(target.pin)) != decision.net
                or target_component is None
                or symbols.get(target.pin.rsplit(".", 1)[0].casefold()) != target.symbol
                or target_component.footprint != target.footprint
                or target.pin.rsplit(".", 1)[0].casefold() in dnp
                or source_pad is None
                or target_pad is None
                or source_pad.net != decision.net
                or target_pad.net != decision.net
                or source_pad.footprint != endpoint.footprint
                or target_pad.footprint != target.footprint
                or source_pad.dnp
                or target_pad.dnp
            ):
                status = "FAIL"
            elif ambiguous_return_components(snapshot, copper, (endpoint.pin, target.pin)):
                status = "NOT_RUN"
            elif copper.find(endpoint.pin) == copper.find(target.pin):
                status = "PASS"
            else:
                status = "FAIL"
            results.append((endpoint.pin, status))
        if not results:
            continue
        # An unconstrained alternative has no copper target to prove.
        unconstrained = any(item.copper_target is None for item in decision.endpoints)
        if decision.selection == "any":
            status = (
                "PASS"
                if unconstrained or any(value == "PASS" for _, value in results)
                else "NOT_RUN"
                if any(value == "NOT_RUN" for _, value in results)
                else "FAIL"
            )
        else:
            status = (
                "FAIL"
                if any(value == "FAIL" for _, value in results)
                else "NOT_RUN"
                if any(value == "NOT_RUN" for _, value in results)
                else "PASS"
            )
        checks.append(
            ElectricalCheck(
                id=f"test-access/pcb-copper/{decision.id}",
                status=status,
                detail="Reviewed access-to-target copper: "
                + ", ".join(f"{pin} {value}" for pin, value in results)
                + (". An alternative has no authored copper target." if unconstrained else "."),
            )
        )
    return tuple(checks)
