"""Project-authored test access checks against netlists and captured PCB evidence."""

from __future__ import annotations

from math import ceil

from .electrical_report_models import ElectricalCheck
from .netlist_contract_models import NetlistContract
from .netlist_pin_assignments import netlist_pin_evidence_index
from .pcb_connectivity_observations import PcbAccessProbeObservation
from .pcb_connectivity_snapshot import PcbConnectivitySnapshot
from .pcb_test_access_board import (
    PcbTestAccessBoardRead,
    PcbTestAccessBoardSource,
    PcbTestAccessBoardUnavailable,
    PcbTestAccessPad,
    parse_pcb_test_access_board,
)
from .pcb_test_access_models import (
    PcbAccessAnalysis,
    PcbAccessProbeRequest,
    PcbAccessProbeRequestSet,
    TestAccessAnalysis,
    TestAccessEndpointRequirement,
)


def _exposed_outer_sides(pads: tuple[PcbTestAccessPad, ...]) -> tuple[str, ...]:
    """Return outer pad sides with both copper and solder-mask declarations."""
    sides: set[str] = set()
    for pad in pads:
        layers = {layer.casefold() for layer in pad.layers}
        if ("f.cu" in layers or "*.cu" in layers) and ("f.mask" in layers or "*.mask" in layers):
            sides.add("front")
        if ("b.cu" in layers or "*.cu" in layers) and ("b.mask" in layers or "*.mask" in layers):
            sides.add("back")
    return tuple(side for side in ("front", "back") if side in sides)


def pcb_accessibility_checks(
    spec: TestAccessAnalysis,
    board: PcbAccessAnalysis,
    board_capture: PcbTestAccessBoardRead,
) -> tuple[ElectricalCheck, ...]:
    """Check exact placed pad/net and outer mask-layer declaration."""
    match parse_pcb_test_access_board(board_capture):
        case PcbTestAccessBoardUnavailable(detail=detail):
            return (
                ElectricalCheck(
                    id="test-access/pcb-accessibility/source",
                    status="FAIL",
                    detail=f"Could not inspect the configured KiCad 10 PCB source: {detail}",
                ),
            )
        case PcbTestAccessBoardSource(footprints=board_footprints):
            footprints = {
                footprint.reference.casefold(): footprint for footprint in board_footprints
            }

    def endpoint_issues(
        endpoint: TestAccessEndpointRequirement, expected_net: str
    ) -> tuple[tuple[str, ...], tuple[str, ...]]:
        footprint = footprints.get(endpoint.reference.casefold())
        if footprint is None:
            return (f"{endpoint.reference} has no placed footprint on the PCB",), ()
        issues: list[str] = []
        if footprint.dnp:
            issues.append(f"{endpoint.reference} is marked DNP on the PCB")
        if footprint.identity != endpoint.footprint:
            issues.append(
                f"{endpoint.reference} PCB footprint is {footprint.identity}; "
                f"expected {endpoint.footprint}"
            )
        pad_number = endpoint.pin.rsplit(".", 1)[1]
        pads = tuple(pad for pad in footprint.pads if pad.number == pad_number)
        if not pads:
            issues.append(f"{endpoint.pin} has no matching pad on the PCB")
            return tuple(issues), ()
        assigned = [pad for pad in pads if pad.net == expected_net]
        if not assigned:
            nets = ", ".join(sorted({pad.net or "unconnected" for pad in pads}))
            issues.append(f"{endpoint.pin} PCB pad is on {nets}; expected {expected_net}")
            return tuple(issues), ()
        exposed_sides = _exposed_outer_sides(tuple(assigned))
        if not exposed_sides:
            issues.append(
                f"{endpoint.pin} is on {expected_net} but has no outer copper and solder-mask layer declaration"
            )
        elif endpoint.approach_side != "either" and endpoint.approach_side not in exposed_sides:
            exposed = ", ".join(exposed_sides)
            issues.append(
                f"{endpoint.pin} exposes {exposed}; expected a {endpoint.approach_side}-side approach"
            )
        return tuple(issues), exposed_sides

    checks: list[ElectricalCheck] = []
    for decision in spec.decisions:
        check_id = f"test-access/pcb-accessibility/{decision.id}"
        if decision.mode != "required":
            checks.append(
                ElectricalCheck(
                    id=check_id,
                    status="NOT_APPLICABLE",
                    detail=f"Net {decision.net} is explicitly excluded: {decision.reason}",
                )
            )
            continue
        results = [
            (endpoint, *endpoint_issues(endpoint, decision.net)) for endpoint in decision.endpoints
        ]
        matching = [(endpoint, sides) for endpoint, issues, sides in results if not issues]
        failures = [
            f"{endpoint.pin}: {'; '.join(issues)}" for endpoint, issues, _sides in results if issues
        ]
        passed = not failures if decision.selection == "all" else bool(matching)
        if passed:
            matched_surfaces = ", ".join(
                f"{endpoint.pin} ({', '.join(sides)})" for endpoint, sides in matching
            )
            detail = (
                f"PCB pad(s) for net {decision.net} match the declared footprint and expose "
                f"the requested outer copper and solder-mask layer declarations: {matched_surfaces}. "
                f"Basis: {board.basis}. "
                "Pad aperture geometry, probe clearance and obstruction are not checked."
            )
        else:
            detail = "; ".join(failures)
        checks.append(
            ElectricalCheck(
                id=check_id,
                status="PASS" if passed else "FAIL",
                detail=detail,
            )
        )
    return tuple(checks)


def pcb_access_probe_request_set(
    spec: TestAccessAnalysis,
) -> PcbAccessProbeRequestSet | None:
    """Build the deterministic native requests for configured probe envelopes."""
    requests: list[PcbAccessProbeRequest] = []
    for decision in spec.decisions:
        if decision.mode != "required":
            continue
        for endpoint in decision.endpoints:
            if endpoint.probe_envelope is None:
                continue
            sides = (
                ("front", "back")
                if endpoint.approach_side == "either"
                else (endpoint.approach_side,)
            )
            requests.extend(
                PcbAccessProbeRequest(endpoint=endpoint.pin, net=decision.net, side=side)
                for side in sides
            )
    if not requests:
        return None
    return PcbAccessProbeRequestSet(
        requests=tuple(
            sorted(
                requests,
                key=lambda item: (item.endpoint.casefold(), item.side, item.net.casefold()),
            )
        )
    )


def pcb_probe_envelope_checks(
    spec: TestAccessAnalysis,
    snapshot: PcbConnectivitySnapshot,
) -> tuple[ElectricalCheck, ...]:
    """Check authored probe envelopes against retained native aperture and pad geometry."""
    request_set = pcb_access_probe_request_set(spec)
    if request_set is None:
        return ()
    observations = {
        (item.endpoint.casefold(), item.side): item for item in snapshot.access_probe_observations
    }
    expected_keys = {(item.endpoint.casefold(), item.side) for item in request_set.requests}
    if expected_keys != set(observations):
        return (
            ElectricalCheck(
                id="test-access/pcb-probe-envelope/evidence",
                status="FAIL",
                detail="Native probe observations do not exactly cover configured endpoint surfaces.",
            ),
        )

    checks: list[ElectricalCheck] = []
    for decision in spec.decisions:
        if decision.mode != "required":
            continue
        endpoint_results: list[tuple[TestAccessEndpointRequirement, bool, tuple[str, ...]]] = []
        for endpoint in decision.endpoints:
            envelope = endpoint.probe_envelope
            if envelope is None:
                continue
            sides = (
                ("front", "back")
                if endpoint.approach_side == "either"
                else (endpoint.approach_side,)
            )
            required_nm = ceil((envelope.tip_diameter_mm / 2 + envelope.clearance_mm) * 1_000_000)
            required_aperture_nm = ceil(
                (envelope.tip_diameter_mm + 2 * envelope.clearance_mm) * 1_000_000
            )
            side_details: list[str] = []
            endpoint_pass = False
            for side in sides:
                observation: PcbAccessProbeObservation | None = observations.get(
                    (endpoint.pin.casefold(), side)
                )
                if observation is None:
                    side_details.append(f"{side}: native observation is missing")
                    continue
                if observation.target_net != decision.net:
                    side_details.append(
                        f"{side}: target pad is on {observation.target_net or 'no net'}; "
                        f"expected {decision.net}"
                    )
                    continue
                if not observation.target_exposed:
                    side_details.append(
                        f"{side}: target pad has no exposed copper and mask surface"
                    )
                    continue
                if observation.target_aperture_shape is None:
                    aperture_clear = False
                    side_details.append(f"{side}: target aperture geometry is unavailable")
                elif observation.target_aperture_shape != "circle":
                    aperture_clear = False
                    side_details.append(
                        f"{side}: target aperture shape is unsupported for deterministic probe-tip fit"
                    )
                else:
                    assert observation.target_aperture_diameter_nm is not None
                    aperture_clear = observation.target_aperture_diameter_nm >= required_aperture_nm
                    side_details.append(
                        f"{side}: circular target mask aperture is "
                        f"{observation.target_aperture_diameter_nm / 1_000_000:.6g} mm; "
                        f"required tip-plus-clearance diameter is "
                        f"{required_aperture_nm / 1_000_000:.6g} mm"
                    )
                if observation.obstacle is None:
                    neighbor_clear = True
                    side_details.append(
                        f"{side}: no different-net exposed pad was observed; "
                        f"required envelope radius is {required_nm / 1_000_000:.6g} mm"
                    )
                else:
                    assert observation.distance_nm is not None
                    neighbor_clear = observation.distance_nm >= required_nm
                    side_details.append(
                        f"{side}: nearest different-net exposed pad {observation.obstacle} "
                        f"({observation.obstacle_net or 'no net'}) is "
                        f"{observation.distance_nm / 1_000_000:.6g} mm from the pad center; "
                        f"required envelope radius is {required_nm / 1_000_000:.6g} mm"
                    )
                side_clear = aperture_clear and neighbor_clear
                endpoint_pass = endpoint_pass or side_clear
            endpoint_results.append((endpoint, endpoint_pass, tuple(side_details)))

        if not endpoint_results:
            continue
        passed = (
            all(item[1] for item in endpoint_results)
            if decision.selection == "all"
            else any(item[1] for item in endpoint_results)
        )
        details = tuple(
            f"{endpoint.pin}: {'; '.join(side_details)}"
            for endpoint, _endpoint_pass, side_details in endpoint_results
        )
        limitation = (
            "Target fit is measured only for circular, undrilled pad apertures from KiCad mask-layer bounds. "
            "Neighbor clearance checks fitted exposed footprint pads from the target pad center; "
            "non-circular target shapes, tracks, vias, zone apertures, component bodies, fixtures, covers "
            "and probe reach are not evaluated."
        )
        checks.append(
            ElectricalCheck(
                id=f"test-access/pcb-probe-envelope/{decision.id}",
                status="PASS" if passed else "FAIL",
                detail=(" ".join(details) + " " + limitation),
            )
        )
    return tuple(checks)


def evaluate_test_access_checks(
    spec: TestAccessAnalysis, observed: NetlistContract
) -> tuple[ElectricalCheck, ...]:
    """Compare required access endpoints with exact component and netlist evidence."""
    components = {
        reference.casefold(): (reference, item) for reference, item in observed.components.items()
    }
    symbols = {
        reference.casefold(): value for reference, value in observed.component_symbols.items()
    }
    dnp = {reference.casefold() for reference in observed.dnp_components}
    pin_numbers = {
        reference.casefold(): {number.casefold() for number in numbers}
        for reference, numbers in observed.component_pin_numbers.items()
    }
    pin_evidence = netlist_pin_evidence_index(observed)
    pin_nets = pin_evidence.net_assignments
    known_pins = pin_evidence.all_reported_pin_keys
    pin_types = pin_evidence.electrical_types_by_pin_key

    def endpoint_issues(endpoint: TestAccessEndpointRequirement, expected_net: str) -> list[str]:
        reference_key = endpoint.reference.casefold()
        component_entry = components.get(reference_key)
        if component_entry is None:
            return [f"{endpoint.reference} is absent from the native netlist"]
        actual_reference, component = component_entry
        issues: list[str] = []
        if reference_key in dnp:
            issues.append(f"{actual_reference} is marked DNP")
        actual_symbol = symbols.get(reference_key)
        if actual_symbol != endpoint.symbol:
            issues.append(
                f"{actual_reference} symbol is {actual_symbol or 'unknown'}; expected {endpoint.symbol}"
            )
        if component.footprint != endpoint.footprint:
            issues.append(
                f"{actual_reference} footprint is {component.footprint or 'empty'}; expected {endpoint.footprint}"
            )
        pin_key = endpoint.pin.casefold()
        reference, number = endpoint.pin.rsplit(".", 1)
        inventory = pin_numbers.get(reference.casefold())
        if inventory is None or number.casefold() not in inventory or pin_key not in known_pins:
            issues.append(f"{endpoint.pin} is absent from the native symbol pin inventory")
        actual_nets = pin_nets.get(pin_key, frozenset())
        if actual_nets != {expected_net}:
            assigned = ", ".join(sorted(actual_nets)) if actual_nets else "unconnected"
            issues.append(f"{endpoint.pin} is assigned to {assigned}; expected {expected_net}")
        actual_type = pin_types.get(pin_key)
        if actual_type != endpoint.electrical_type.casefold():
            issues.append(
                f"{endpoint.pin} electrical type is {actual_type or 'unavailable'}; "
                f"expected {endpoint.electrical_type}"
            )
        return issues

    checks: list[ElectricalCheck] = []
    for decision in spec.decisions:
        check_id = f"test-access/schematic/{decision.id}"
        if decision.mode != "required":
            if decision.net not in observed.nets:
                checks.append(
                    ElectricalCheck(
                        id=check_id,
                        status="FAIL",
                        detail=(
                            f"Explicitly scoped net {decision.net} is absent from the native netlist; "
                            "review whether the exclusion is stale."
                        ),
                    )
                )
                continue
            checks.append(
                ElectricalCheck(
                    id=check_id,
                    status="NOT_APPLICABLE",
                    detail=(
                        f"Net {decision.net} is explicitly excluded from test-access coverage: "
                        f"{decision.reason} Basis: {decision.basis}."
                    ),
                )
            )
            continue

        findings = [
            (endpoint, endpoint_issues(endpoint, decision.net)) for endpoint in decision.endpoints
        ]
        matches = [endpoint for endpoint, issues in findings if not issues]
        if decision.selection == "all":
            failures = [
                f"{endpoint.reference}.{endpoint.pin.rsplit('.', 1)[1]} ({endpoint.kind}): "
                + "; ".join(issues)
                for endpoint, issues in findings
                if issues
            ]
            passed = not failures
            detail = (
                f"All {len(decision.endpoints)} declared access endpoint(s) match net {decision.net}. "
                f"Basis: {decision.basis}."
                if passed
                else "; ".join(failures)
            )
        else:
            passed = bool(matches)
            detail = (
                f"At least one of {len(decision.endpoints)} declared access endpoint(s) matches "
                f"net {decision.net}: {', '.join(item.pin for item in matches)}. Basis: {decision.basis}."
                if passed
                else "; ".join(
                    f"{endpoint.pin}: {'; '.join(issues)}" for endpoint, issues in findings
                )
            )
        checks.append(
            ElectricalCheck(
                id=check_id,
                status="PASS" if passed else "FAIL",
                detail=detail,
            )
        )
    return tuple(checks)
