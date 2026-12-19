"""Reviewed schematic connectivity, power budgets and model bindings."""

from __future__ import annotations

import hashlib
import os
import stat
from fractions import Fraction
from pathlib import Path
from typing import Protocol

from kicad_tooling.hwrepo.analysis_state_models import AnalysisNotApplicable, AnalysisPending
from kicad_tooling.hwrepo.connector_electrical_metadata import (
    validate_connector_electrical_metadata,
)
from kicad_tooling.hwrepo.electrical_analysis_contract_models import ElectricalAnalysisContract
from kicad_tooling.hwrepo.electrical_simulation_models import (
    HighFrequencyAnalysis,
    PowerAnalysis,
    SimulationCase,
)
from kicad_tooling.hwrepo.grounding_models import GroundingAnalysis
from kicad_tooling.hwrepo.pcb_test_access_models import PcbAccessAnalysis, TestAccessAnalysis

from .contracts import parse_model_text, read_model, repo_path
from .discovery import load_config
from .electrical_report_models import (
    BoundElectricalInputs,
    ElectricalCheck,
    ElectricalInputBindingRole,
    ElectricalInputDigest,
)
from .model_primitives import Digest, RepositoryPath
from .netlist_contract_models import NetlistContract
from .netlist_pin_assignments import (
    ambiguous_native_pin_spellings,
    native_open_pins,
    netlist_pin_net_assignments,
)
from .pin_complete_inventory import incomplete_symbol_pins
from .pin_relationship_checks import pin_relationship_checks as _pin_relationship_checks
from .power_connectivity_copper import validate_direct_power_copper_source
from .power_path_electrical_consistency import validate_power_path_electrical_consistency
from .power_rail_overload_duty import rail_overload_duty_check
from .power_rail_overload_energy import rail_overload_energy_check
from .power_rail_repeated_rms import rail_repeated_rms_check
from .power_rail_repeated_start import rail_repeated_energy_check, rail_repeated_start_check
from .power_rail_startup_charge import rail_startup_charge_check
from .power_rail_watt_limits import rail_watt_checks
from .power_startup_envelope import (
    finite_power_measure,
    power_current_totals,
    startup_overload_duration,
)
from .project_models import (
    ProjectConfig,
    ProjectKind,
    ProjectManifest,
)
from .project_source_hashes import hash_project_sources as hashes
from .return_nets import return_net_groups
from .selection import resolve_project
from .source_state_models import SourceHashInventory

pin_relationship_checks = _pin_relationship_checks


class _ModeledAnalysisSection(Protocol):
    @property
    def mode(self) -> str: ...


def regular_input_bytes(path: Path) -> bytes:
    """Read stable regular analysis input without following links or blocking on a FIFO."""
    if not stat.S_ISREG(path.lstat().st_mode):
        raise ValueError(f"Electrical input must be a regular file: {path}")
    descriptor = os.open(
        path, os.O_RDONLY | getattr(os, "O_NOFOLLOW", 0) | getattr(os, "O_NONBLOCK", 0)
    )
    with os.fdopen(descriptor, "rb") as stream:
        before = os.fstat(stream.fileno())
        if not stat.S_ISREG(before.st_mode):
            raise ValueError(f"Electrical input must be a regular file: {path}")
        data = stream.read()
        after = os.fstat(stream.fileno())
    if (before.st_dev, before.st_ino, before.st_size, before.st_mtime_ns, before.st_ctime_ns) != (
        after.st_dev,
        after.st_ino,
        after.st_size,
        after.st_mtime_ns,
        after.st_ctime_ns,
    ):
        raise ValueError(f"Electrical input changed while reading: {path}")
    return data


def model_digest(path: Path) -> str:
    """Hash exactly the regular model bytes that are safe to read."""
    return hashlib.sha256(regular_input_bytes(path)).hexdigest()


def selected_config(root: Path, project_id: str) -> ProjectConfig:
    project = resolve_project(root, project_id)
    return load_config(root, project.config)


def simulation_cases(contract: ElectricalAnalysisContract) -> tuple[SimulationCase, ...]:
    cases: list[SimulationCase] = []
    power: PowerAnalysis | AnalysisNotApplicable | AnalysisPending = contract.power
    if isinstance(power, PowerAnalysis):
        cases.extend((*power.startup, *power.steady_state))
    high_frequency: HighFrequencyAnalysis | AnalysisNotApplicable | AnalysisPending = (
        contract.high_frequency
    )
    if isinstance(high_frequency, HighFrequencyAnalysis):
        cases.extend((*high_frequency.sweeps, *high_frequency.waveforms))
    return tuple(cases)


def load_analysis(root: Path, config: ProjectConfig) -> ElectricalAnalysisContract | None:
    if config.electrical is None:
        return None
    if config.kind not in {ProjectKind.PCB, ProjectKind.SCHEMATIC}:
        raise ValueError("Electrical analysis requires an authoritative pcb or schematic project")
    contract = parse_model_text(
        regular_input_bytes(repo_path(root, config.electrical)).decode("utf-8"),
        ElectricalAnalysisContract,
    )
    if contract.project_id != config.project_id:
        raise ValueError("Electrical contract belongs to another project")
    validate_direct_power_copper_source(
        contract.power_connectivity, authoritative_pcb=config.kind is ProjectKind.PCB
    )
    validate_connector_electrical_metadata(contract, config.connector_reviews)
    if config.design_lint is not None:
        validate_power_path_electrical_consistency(
            config.design_lint.power_path_map, contract, config.connector_reviews
        )
    return contract


def bound_inputs(
    root: Path, config: ProjectConfig, contract: ElectricalAnalysisContract
) -> BoundElectricalInputs:
    """Check reviewed model/design hashes and inventory every input used by this run."""
    root = root.resolve()
    source = hashes(root, config.source_roots)
    if set(source) != set(config.required_inputs):
        raise ValueError("Repair the declared design source inventory before electrical analysis")
    project = resolve_project(root, config.project_id)
    manifest_path = repo_path(root, project.config)
    manifest = read_model(manifest_path, ProjectManifest)
    checks_path = repo_path(manifest_path.parent, manifest.checks)
    input_records: dict[RepositoryPath, tuple[Digest, list[ElectricalInputBindingRole]]] = {}

    def record_input(
        path: RepositoryPath, source_sha256: Digest, role: ElectricalInputBindingRole
    ) -> None:
        existing = input_records.get(path)
        if existing is None:
            input_records[path] = (source_sha256, [role])
            return
        if existing[0] != source_sha256:
            raise ValueError(f"Electrical input changed while binding: {path}")
        if role not in existing[1]:
            existing[1].append(role)

    for path, source_sha256 in source.items():
        record_input(path, source_sha256, "design-source")
    input_files: tuple[tuple[Path, ElectricalInputBindingRole], ...] = (
        (manifest_path, "project-manifest"),
        (checks_path, "project-checks"),
        (repo_path(root, config.electrical or ""), "electrical-requirements"),
    )
    for path, role in input_files:
        record_input(path.relative_to(root).as_posix(), model_digest(path), role)
    for case in simulation_cases(contract):
        if dict(case.source_sha256) != source:
            raise ValueError(f"{case.id}: stale or incomplete reviewed design source hashes")
        for name, expected in case.model_sha256.items():
            path = repo_path(root, name)
            if not path.is_relative_to(manifest_path.parent) and name not in config.required_inputs:
                raise ValueError(
                    f"{case.id}: model outside project is not a declared shared input: {name}"
                )
            if "build" in path.relative_to(root).parts:
                raise ValueError(f"{case.id}: generated build output cannot be a model source")
            actual = model_digest(path)
            if actual != expected:
                raise ValueError(f"{case.id}: stale reviewed model hash: {name}")
            record_input(name, actual, "simulation-model")
    return BoundElectricalInputs(
        entries=tuple(
            ElectricalInputDigest(
                source_path=path,
                source_sha256=source_sha256,
                roles=tuple(roles),
            )
            for path, (source_sha256, roles) in input_records.items()
        )
    )


def bind_electrical_inputs(
    root: Path,
    config: ProjectConfig,
    contract: ElectricalAnalysisContract,
    expected: SourceHashInventory | None = None,
    *,
    mismatch_message: str = "Electrical inputs changed during analysis",
) -> BoundElectricalInputs:
    """Bind the parsed records to current inputs and recheck an existing binding."""
    actual = bound_inputs(root, config, contract)
    if (
        selected_config(root, config.project_id) != config
        or load_analysis(root, config) != contract
    ):
        message = (
            "Electrical configuration or requirements changed while binding inputs"
            if expected is None
            else mismatch_message
        )
        raise ValueError(message)
    if expected is not None and actual.all_sha256 != expected:
        raise ValueError(mismatch_message)
    return actual


def grounding_checks(
    spec: GroundingAnalysis | AnalysisNotApplicable | AnalysisPending, observed: NetlistContract
) -> tuple[ElectricalCheck, ...]:
    if isinstance(spec, AnalysisPending):
        groups = return_net_groups(observed)
        names = ", ".join("/".join(group.nets) for group in groups[:5])
        hint = f" Possible split returns need connector-pinout review: {names}." if groups else ""
        return (
            ElectricalCheck(id="grounding", status="NOT_CONFIGURED", detail=spec.reason + hint),
        )
    if isinstance(spec, AnalysisNotApplicable):
        return (ElectricalCheck(id="grounding", status="NOT_APPLICABLE", detail=spec.reason),)
    results: list[ElectricalCheck] = []
    open_pins = native_open_pins(observed)
    occurrences = netlist_pin_net_assignments(observed)
    net_name_counts: dict[str, int] = {}
    for name in observed.nets:
        key = name.casefold()
        net_name_counts[key] = net_name_counts.get(key, 0) + 1
    unusable = ambiguous_native_pin_spellings(observed) | {
        pin.casefold()
        for pin, kind in observed.pin_electrical_types.items()
        if kind.strip().casefold() == "no_connect"
    }
    covered: set[str] = set()
    components = {reference.casefold() for reference in observed.components}
    dnp = {reference.casefold() for reference in observed.dnp_components}
    for domain in spec.domains:
        incomplete = (
            incomplete_symbol_pins(observed, domain.pins)
            if spec.require_complete_symbol_inventory
            else ()
        )
        expected = set(domain.pins)
        expected_keys = {pin.casefold() for pin in expected}
        actual = set(observed.nets.get(domain.net, ()))
        actual_keys = {pin.casefold() for pin in actual}
        missing = sorted(pin for pin in expected if pin.casefold() not in actual_keys)
        extra = sorted(pin for pin in actual if pin.casefold() not in expected_keys)
        multiple = sorted(
            pin
            for pin in expected
            if pin.casefold() in open_pins
            or pin.casefold() in unusable
            or occurrences.get(pin.casefold()) != (domain.net,)
        )
        missing_components = sorted(
            pin for pin in expected if pin.rsplit(".", 1)[0].casefold() not in components
        )
        dnp_components = sorted(
            {pin.rsplit(".", 1)[0] for pin in expected if pin.rsplit(".", 1)[0].casefold() in dnp}
        )
        covered.update(pin.rsplit(".", 1)[0].casefold() for pin in expected)
        failed = bool(
            missing
            or extra
            or multiple
            or missing_components
            or dnp_components
            or incomplete
            or net_name_counts.get(domain.net.casefold(), 0) > 1
        )
        results.append(
            ElectricalCheck(
                id=f"grounding/{domain.net}",
                status="FAIL" if failed else "PASS",
                detail=(
                    f"Missing pins={missing}; unexpected pins={extra}; wrong/ambiguous net={multiple}; "
                    f"unknown components={missing_components}; DNP components={dnp_components}; "
                    f"incomplete native inventories={incomplete}"
                    + (
                        f"; ambiguous native net name={domain.net}"
                        if net_name_counts.get(domain.net.casefold(), 0) > 1
                        else ""
                    )
                    if failed
                    else f"All {len(expected)} declared ground pins match the exported schematic net."
                ),
            )
        )
    groups = return_net_groups(observed)
    candidates = {name for group in groups for name in group.nets}
    declared = {domain.net for domain in spec.domains}
    exceptions = set(spec.reviewed_return_exceptions)
    unreviewed = sorted(candidates - declared - exceptions)
    stale_exceptions = sorted(exceptions - candidates)
    if groups or exceptions:
        pins = {name: observed.nets[name] for name in unreviewed}
        failed = bool(unreviewed or stale_exceptions)
        results.append(
            ElectricalCheck(
                id="grounding/return-net-review",
                status="FAIL" if failed else "PASS",
                detail=(
                    f"Numbered return nets without reviewed ground domains or reasoned "
                    f"exceptions={pins}; stale or noncandidate exceptions={stale_exceptions}. "
                    "Check connector pinout and intended common or isolated returns."
                    if failed
                    else "All observed numbered return nets have reviewed ground domains or "
                    "reasoned exceptions."
                ),
            )
        )
    exemptions = {reference.casefold() for reference in spec.exempt_components}
    missing_coverage = sorted(components - covered - exemptions)
    stale = sorted((covered | exemptions) - components)
    conflicting = sorted(covered & exemptions)
    results.append(
        ElectricalCheck(
            id="grounding/component-coverage",
            status="FAIL" if missing_coverage or stale or conflicting else "PASS",
            detail=(
                f"Components without ground-pin review={missing_coverage}; "
                f"unknown components={stale}; grounded and exempt={conflicting}"
            ),
        )
    )
    return tuple(results)


def power_budget_checks(
    spec: PowerAnalysis | AnalysisNotApplicable | AnalysisPending,
) -> tuple[ElectricalCheck, ...]:
    if isinstance(spec, AnalysisPending):
        return (ElectricalCheck(id="power", status="NOT_CONFIGURED", detail=spec.reason),)
    if isinstance(spec, AnalysisNotApplicable):
        return (ElectricalCheck(id="power", status="NOT_APPLICABLE", detail=spec.reason),)
    results: list[ElectricalCheck] = []
    for rail in spec.rails:
        results.extend(rail_watt_checks(rail))
        energy = rail_overload_energy_check(rail)
        if energy is not None:
            results.append(energy)
        repeated = rail_repeated_start_check(rail)
        if repeated is not None:
            results.append(repeated)
        repeated_energy = rail_repeated_energy_check(rail)
        if repeated_energy is not None:
            results.append(repeated_energy)
        rms = rail_repeated_rms_check(rail)
        if rms is not None:
            results.append(rms)
        charge = rail_startup_charge_check(rail)
        if charge is not None:
            results.append(charge)
        duty = rail_overload_duty_check(rail)
        if duty is not None:
            results.append(duty)
        steady, peak = power_current_totals(rail)
        duration = startup_overload_duration(rail)
        for name, value, limit, unit in (
            ("steady-current", steady, rail.continuous_limit_a, "A"),
            ("startup-current", peak, rail.peak_limit_a, "A"),
            (
                "startup-duration",
                duration,
                rail.peak_duration_limit_s,
                "s",
            ),
        ):
            display = None if value is None else finite_power_measure(Fraction(str(value)))
            results.append(
                ElectricalCheck(
                    id=f"power/{rail.id}/{name}",
                    status="PASS"
                    if value is not None and Fraction(str(value)) <= Fraction(str(limit))
                    else "FAIL",
                    observed=display,
                    unit=unit,
                    detail=(
                        f"Simultaneous load budget {display:g} {unit}; limit {limit:g} {unit}."
                        if display is not None
                        else (
                            "Steady demand exceeds the continuous current limit; duration is unbounded."
                            if value is None
                            else f"Simultaneous load budget exceeds report range; limit {limit:g} {unit}."
                        )
                    ),
                )
            )
        results.append(
            ElectricalCheck(
                id=f"power/{rail.id}/steady-power",
                status="PASS",
                observed=finite_power_measure(steady * Fraction(str(rail.voltage_v))),
                unit="W",
                detail="Calculated input demand at the declared nominal rail voltage; not thermal validation.",
            )
        )
    return tuple(results)


def pending_sections(contract: ElectricalAnalysisContract) -> tuple[str, ...]:
    sections: tuple[tuple[str, _ModeledAnalysisSection | None], ...] = (
        ("grounding", contract.grounding),
        ("pcb_return_paths", contract.pcb_return_paths),
        ("pin_connectivity", contract.pin_connectivity),
        ("i2c_pullups", contract.i2c_pullups),
        ("can_termination", contract.can_termination),
        ("usb_c", contract.usb_c),
        ("spi", contract.spi),
        ("serial_peers", contract.serial_peers),
        ("digital_peer_voltages", contract.digital_peer_voltages),
        ("component_voltage_ratings", contract.component_voltage_ratings),
        ("component_power_ratings", contract.component_power_ratings),
        ("connector_contact_ratings", contract.connector_contact_ratings),
        ("mosfet_stress", contract.mosfet_stress),
        ("rs485", contract.rs485),
        ("control_inputs", contract.control_inputs),
        ("power", contract.power),
        ("power_connectivity", contract.power_connectivity),
        ("high_frequency", contract.high_frequency),
    )
    pending = tuple(
        name for name, section in sections if section is not None and section.mode == "pending"
    )
    test_access: TestAccessAnalysis | AnalysisNotApplicable | AnalysisPending | None = (
        contract.test_access
    )
    if test_access is None:
        return (*pending, "test_access")
    if isinstance(test_access, TestAccessAnalysis):
        accessibility: PcbAccessAnalysis | AnalysisNotApplicable | AnalysisPending = (
            test_access.pcb_accessibility
        )
        if accessibility.mode == "pending":
            return (*pending, "test_access.pcb_accessibility")
    return pending


def policy_issues(root: Path, config: ProjectConfig) -> tuple[str, ...]:
    """Portable checks validate requirements/models/budgets, never claim a simulation ran."""
    try:
        contract = load_analysis(root, config)
        if contract is None:
            return ()
        pending = pending_sections(contract)
        if pending:
            return (
                (
                    f"Pending electrical requirements: {', '.join(pending)}. "
                    "Complete tests/electrical.json using the electrical quickstart."
                ),
            )
        bound_inputs(root, config, contract)
        from .spice import expanded_deck

        for case in simulation_cases(contract):
            expanded_deck(root, case)
        return tuple(
            f"{row.id}: {row.detail}"
            for row in power_budget_checks(contract.power)
            if row.status == "FAIL"
        )
    except (OSError, ValueError) as exc:
        return (str(exc),)
