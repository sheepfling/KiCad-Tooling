"""Project-authored test and service access checks against native netlists."""

from __future__ import annotations

from math import ceil
from pathlib import Path

from .casefold_mapping_lookup import casefolded_unique_index
from .electrical_report_models import ElectricalCheck
from .native_pin_evidence import exact_native_pin_assignments
from .native_pin_identity import native_pin_key
from .netlist_contract_models import NetlistContract
from .pcb_connectivity_observations import PcbAccessProbeObservation
from .pcb_connectivity_snapshot import PcbConnectivitySnapshot
from .pcb_test_access_models import (
    PcbAccessAnalysis,
    PcbAccessProbeRequest,
    PcbAccessProbeRequestSet,
    TestAccessAnalysis,
    TestAccessEndpointRequirement,
)
from .rating_utilization import exact_measure
from .test_access_board_source import board_footprints, exposed_outer_sides


def pcb_accessibility_checks(
    spec: TestAccessAnalysis, board: PcbAccessAnalysis, board_path: Path
) -> tuple[ElectricalCheck, ...]:
    """Check exact placed pad/net and outer mask-layer declaration."""
    try:
        footprints = board_footprints(board_path)
    except (OSError, ValueError) as exc:
        return (
            ElectricalCheck(
                id="test-access/pcb-accessibility/source",
                status="FAIL",
                detail=f"Could not inspect the configured KiCad 10 PCB source: {exc}",
            ),
        )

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
        pads = footprint.pads.get(endpoint.pin.rsplit(".", 1)[1], ())
        if not pads:
            issues.append(f"{endpoint.pin} has no matching pad on the PCB")
            return tuple(issues), ()
        assigned = [pad for pad in pads if pad.net == expected_net]
        if len(assigned) != len(pads):
            nets = ", ".join(sorted({pad.net or "unconnected" for pad in pads}))
            issues.append(f"{endpoint.pin} PCB pad is on {nets}; expected {expected_net}")
            return tuple(issues), ()
        exposed_sides = exposed_outer_sides(tuple(assigned))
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
        endpoint_results: list[tuple[TestAccessEndpointRequirement, str, tuple[str, ...]]] = []
        for endpoint in decision.endpoints:
            envelope = endpoint.probe_envelope
            if envelope is None:
                continue
            sides = (
                ("front", "back")
                if endpoint.approach_side == "either"
                else (endpoint.approach_side,)
            )
            radius_mm = exact_measure(envelope.tip_diameter_mm) / 2 + exact_measure(
                envelope.clearance_mm
            )
            required_nm = ceil(radius_mm * 1_000_000)
            required_aperture_nm = ceil(radius_mm * 2_000_000)
            side_details: list[str] = []
            side_results: list[str] = []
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
                elif observation.target_aperture_shape not in {"circle", "oval", "rectangle"}:
                    aperture_clear = False
                    side_details.append(
                        f"{side}: target aperture shape is unsupported for deterministic probe-tip fit"
                    )
                else:
                    assert observation.target_aperture_diameter_nm is not None
                    aperture_clear = observation.target_aperture_diameter_nm >= required_aperture_nm
                    aperture_label = (
                        "circular target mask aperture is"
                        if observation.target_aperture_shape == "circle"
                        else (
                            f"{observation.target_aperture_shape} target mask aperture "
                            "inscribed-circle diameter is"
                        )
                    )
                    side_details.append(
                        f"{side}: {aperture_label} "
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
                if not neighbor_clear:
                    side_results.append("FAIL")
                elif observation.target_aperture_shape not in {"circle", "oval", "rectangle"}:
                    side_results.append("NOT_RUN")
                else:
                    side_results.append("PASS" if aperture_clear else "FAIL")
            if len(side_results) < len(sides):
                # Missing observations cannot establish fit. A witnessed unavailable
                # surface is a failure for that side.
                side_results.extend(["FAIL"] * (len(sides) - len(side_results)))
            endpoint_status = (
                "PASS"
                if "PASS" in side_results
                else "NOT_RUN"
                if "NOT_RUN" in side_results
                else "FAIL"
            )
            endpoint_results.append((endpoint, endpoint_status, tuple(side_details)))

        if not endpoint_results:
            continue
        # An alternative without an authored envelope has no probe constraint.
        # Joint evaluation still requires that same endpoint to pass the other stages.
        unconstrained_alternative = decision.selection == "any" and any(
            endpoint.probe_envelope is None for endpoint in decision.endpoints
        )
        statuses = [item[1] for item in endpoint_results]
        if decision.selection == "all":
            status = (
                "FAIL" if "FAIL" in statuses else "NOT_RUN" if "NOT_RUN" in statuses else "PASS"
            )
        else:
            status = (
                "PASS"
                if unconstrained_alternative or "PASS" in statuses
                else "NOT_RUN"
                if "NOT_RUN" in statuses
                else "FAIL"
            )
        details = tuple(
            f"{endpoint.pin}: {'; '.join(side_details)}"
            for endpoint, _endpoint_pass, side_details in endpoint_results
        )
        limitation = (
            "Target fit is measured only for circular, oval, or rectangular undrilled pad apertures "
            "from KiCad mask-layer bounds; oval and rectangle fit use the smaller native axis. "
            "Neighbor clearance uses a conservative mask-expansion allowance for fitted exposed "
            "footprint pads from the target pad center; "
            "custom and other pad shapes, tracks, vias, zone apertures, component bodies, fixtures, covers "
            "and probe reach are not evaluated."
        )
        if unconstrained_alternative:
            details += (
                (
                    "An approved alternative has no authored probe envelope. "
                    "Joint access checks must establish its other stages."
                ),
            )
        checks.append(
            ElectricalCheck(
                id=f"test-access/pcb-probe-envelope/{decision.id}",
                status=status,
                detail=(" ".join(details) + " " + limitation),
            )
        )
    return tuple(checks)


def evaluate_test_access_checks(
    spec: TestAccessAnalysis, observed: NetlistContract
) -> tuple[ElectricalCheck, ...]:
    """Compare required access endpoints with exact component and netlist evidence."""
    reliable = exact_native_pin_assignments(observed)
    components = casefolded_unique_index(
        {reference: (reference, item) for reference, item in observed.components.items()}
    )
    symbols = casefolded_unique_index(observed.component_symbols)
    dnp = {reference.casefold() for reference in observed.dnp_components}
    pin_numbers = {
        reference: set(numbers)
        for reference, numbers in casefolded_unique_index(observed.component_pin_numbers).items()
        if len({number.casefold() for number in numbers}) == len(numbers)
    }
    pin_types = {
        pin: value.casefold()
        for pin, value in casefolded_unique_index(observed.pin_electrical_types).items()
    }
    pin_nets: dict[str, set[str]] = {}
    for net, pins in observed.nets.items():
        for pin in pins:
            pin_nets.setdefault(pin.casefold(), set()).add(net)
    known_pins = {
        f"{reference}.{number}".casefold()
        for reference, numbers in observed.component_pin_numbers.items()
        for number in numbers
    }
    known_pins.update(pin.casefold() for pin in observed.pin_functions)
    known_pins.update(pin.casefold() for pin in observed.pin_electrical_types)
    known_pins.update(pin.casefold() for pins in observed.nets.values() for pin in pins)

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
        if inventory is None or number not in inventory or pin_key not in known_pins:
            issues.append(f"{endpoint.pin} is absent from the native symbol pin inventory")
        actual_nets = pin_nets.get(pin_key, set())
        if actual_nets != {expected_net}:
            assigned = ", ".join(sorted(actual_nets)) if actual_nets else "unconnected"
            issues.append(f"{endpoint.pin} is assigned to {assigned}; expected {expected_net}")
        elif reliable.get(native_pin_key(endpoint.pin)) != expected_net:
            issues.append(f"{endpoint.pin} native assignment is ambiguous or unverified")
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
