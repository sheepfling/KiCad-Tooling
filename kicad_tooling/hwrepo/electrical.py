"""Reviewed schematic connectivity, power budgets and model bindings."""

from __future__ import annotations

import hashlib
import os
import stat
from pathlib import Path
from typing import Protocol

from kicad_tooling.hwrepo.analysis_state_models import AnalysisNotApplicable, AnalysisPending
from kicad_tooling.hwrepo.electrical_analysis_contract_models import ElectricalAnalysisContract
from kicad_tooling.hwrepo.electrical_simulation_models import (
    HighFrequencyAnalysis as HighFrequencyAnalysis,  # noqa: PLC0414 - compatibility re-export
)
from kicad_tooling.hwrepo.electrical_simulation_models import (
    PowerAnalysis,
)
from kicad_tooling.hwrepo.electrical_simulation_models import (
    SimulationCase as SimulationCase,  # noqa: PLC0414 - compatibility re-export
)
from kicad_tooling.hwrepo.grounding_models import GroundingAnalysis
from kicad_tooling.hwrepo.grounding_return_pin_coverage import (
    grounding_return_component_pin_role_check,
    grounding_return_pin_coverage_check,
    pending_ground_return_pin_hint,
)
from kicad_tooling.hwrepo.pcb_test_access_models import TestAccessAnalysis
from kicad_tooling.hwrepo.pin_connectivity_models import PinConnectivityAnalysis

from .contracts import parse_model_text, read_model, repo_path
from .discovery import load_config
from .electrical_report_models import (
    BoundElectricalInputs,
    ElectricalCheck,
    ElectricalInputBindingRole,
    ElectricalInputDigest,
)
from .electrical_simulation_cases import simulation_cases
from .model_primitives import Digest, RepositoryPath
from .netlist_contract_models import NetlistContract
from .netlist_pin_assignments import netlist_exact_pin_net_index
from .project_models import (
    ProjectConfig,
    ProjectKind,
    ProjectManifest,
)
from .project_source_hashes import hash_project_sources as hashes
from .return_nets import return_net_groups
from .selection import resolve_project
from .source_state_models import SourceHashInventory


class _ModeledAnalysisSection(Protocol):
    @property
    def mode(self) -> str: ...


def production_pin_connectivity_required(config: ProjectConfig) -> bool:
    """Return whether this project profile requires an explicit pin assessment."""
    return config.assurance_profile == "production" and config.kind in {
        ProjectKind.PCB,
        ProjectKind.SCHEMATIC,
    }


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
        hint += pending_ground_return_pin_hint(observed)
        return (
            ElectricalCheck(id="grounding", status="NOT_CONFIGURED", detail=spec.reason + hint),
        )
    if isinstance(spec, AnalysisNotApplicable):
        return (ElectricalCheck(id="grounding", status="NOT_APPLICABLE", detail=spec.reason),)
    results: list[ElectricalCheck] = []
    covered: set[str] = set()
    pin_nets = netlist_exact_pin_net_index(observed)
    for domain in spec.domains:
        expected = set(domain.pins)
        actual = set(observed.nets.get(domain.net, ()))
        missing = sorted(expected - actual)
        extra = sorted(actual - expected)
        multiple = sorted(pin for pin in expected if pin_nets.get(pin) != {domain.net})
        missing_components = sorted(
            pin for pin in expected if pin.rsplit(".", 1)[0] not in observed.components
        )
        covered.update(pin.rsplit(".", 1)[0] for pin in expected)
        failed = bool(missing or extra or multiple or missing_components)
        results.append(
            ElectricalCheck(
                id=f"grounding/{domain.net}",
                status="FAIL" if failed else "PASS",
                detail=(
                    f"Missing pins={missing}; unexpected pins={extra}; wrong/ambiguous net={multiple}; "
                    f"unknown components={missing_components}"
                    if failed
                    else f"All {len(expected)} declared ground pins match the exported schematic net."
                ),
            )
        )
    results.append(grounding_return_pin_coverage_check(spec, observed))
    results.append(grounding_return_component_pin_role_check(spec, observed))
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
    exemptions = set(spec.exempt_components)
    covered.update(pin.rsplit(".", 1)[0] for pin in spec.reviewed_return_pin_exceptions)
    components = set(observed.components)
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


def pin_relationship_checks(
    spec: PinConnectivityAnalysis, observed: NetlistContract
) -> tuple[ElectricalCheck, ...]:
    """Check approved pin relationships against exact exported schematic nets."""
    pin_nets = netlist_exact_pin_net_index(observed)
    results: list[ElectricalCheck] = []
    for rule in spec.rules:
        actual = {pin: tuple(sorted(pin_nets.get(pin, ()))) for pin in rule.pins}
        single = {pin: nets[0] for pin, nets in actual.items() if len(nets) == 1}
        unknown = sorted(
            pin for pin in rule.pins if pin.rsplit(".", 1)[0] not in observed.components
        )
        unknown_pins = sorted(
            pin
            for pin in rule.pins
            if pin.rsplit(".", 1)[0] in observed.component_pin_numbers
            and pin.rsplit(".", 1)[1] not in observed.component_pin_numbers[pin.rsplit(".", 1)[0]]
        )
        missing_pin_inventory = sorted(
            {
                pin.rsplit(".", 1)[0]
                for pin in rule.pins
                if rule.topology in {"assigned", "unconnected"}
                and (rule.topology == "unconnected" or not actual[pin])
                and pin.rsplit(".", 1)[0] in observed.components
                and pin.rsplit(".", 1)[0] not in observed.component_pin_numbers
            }
        )
        connected = len(single) == len(rule.pins) and not unknown and not unknown_pins
        if rule.topology == "common_net":
            passed = (
                connected
                and len(set(single.values())) == 1
                and (rule.net is None or next(iter(single.values())) == rule.net)
            )
            requirement = f"one net{f' named {rule.net}' if rule.net else ''}"
        elif rule.topology == "separate_nets":
            passed = connected and len(set(single.values())) == len(rule.pins)
            requirement = "a distinct net for each pin"
        elif rule.topology == "assigned":
            passed = connected and not missing_pin_inventory
            requirement = "exactly one assigned net for each pin"
        else:
            passed = (
                not unknown
                and not unknown_pins
                and not missing_pin_inventory
                and all(not nets for nets in actual.values())
            )
            requirement = "no net assignment (intentionally unused)"
        inventory_detail = (
            f"; missing symbol pin inventory={missing_pin_inventory}"
            if missing_pin_inventory
            else ""
        )
        results.append(
            ElectricalCheck(
                id=f"pin-connectivity/{rule.id}",
                status="PASS" if passed else "FAIL",
                detail=(
                    f"All {len(rule.pins)} reviewed pins have {requirement}."
                    if passed
                    else f"Expected {requirement}; observed={actual}; unknown components={unknown}; "
                    f"unknown symbol pins={unknown_pins}{inventory_detail}."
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
        steady = sum(load.steady_a for load in rail.loads)
        # A load cannot contribute less than its steady demand to a worst-case startup budget.
        peak = sum(max(load.startup_a, load.steady_a) for load in rail.loads)
        duration = max(load.startup_s for load in rail.loads)
        for name, value, limit, unit in (
            ("steady-current", steady, rail.continuous_limit_a, "A"),
            ("startup-current", peak, rail.peak_limit_a, "A"),
            (
                "startup-duration",
                duration if peak > rail.continuous_limit_a else 0.0,
                rail.peak_duration_limit_s,
                "s",
            ),
        ):
            results.append(
                ElectricalCheck(
                    id=f"power/{rail.id}/{name}",
                    status="PASS" if value <= limit else "FAIL",
                    observed=value,
                    unit=unit,
                    detail=f"Simultaneous load budget {value:g} {unit}; limit {limit:g} {unit}.",
                )
            )
        results.append(
            ElectricalCheck(
                id=f"power/{rail.id}/steady-power",
                status="PASS",
                observed=steady * rail.voltage_v,
                unit="W",
                detail="Calculated input demand at the declared nominal rail voltage; not thermal validation.",
            )
        )
    return tuple(results)


def pending_sections(
    contract: ElectricalAnalysisContract,
    *,
    project_config: ProjectConfig | None = None,
) -> tuple[str, ...]:
    """List pending sections and production-required assessments that are absent."""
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
    if (
        project_config is not None
        and production_pin_connectivity_required(project_config)
        and contract.pin_connectivity is None
    ):
        pending = (*pending, "pin_connectivity")
    if (
        project_config is not None
        and production_pin_connectivity_required(project_config)
        and isinstance(contract.pin_connectivity, PinConnectivityAnalysis)
        and contract.pin_connectivity.scope != "all_reviewed_connector_pins"
    ):
        pending = (*pending, "pin_connectivity.connector_coverage")
    test_access: TestAccessAnalysis | AnalysisNotApplicable | AnalysisPending | None = (
        contract.test_access
    )
    if test_access is None:
        return (*pending, "test_access")
    if test_access.mode == "pending":
        return (*pending, "test_access")
    if test_access.mode == "required" and test_access.pcb_accessibility.mode == "pending":
        return (*pending, "test_access.pcb_accessibility")
    return pending


def policy_issues(root: Path, config: ProjectConfig) -> tuple[str, ...]:
    """Validate authored requirements; production projects need explicit pin-relationship scope."""
    try:
        contract = load_analysis(root, config)
        if contract is None:
            if production_pin_connectivity_required(config):
                detail = (
                    "Production PCB and schematic projects must declare an electrical contract "
                    "and set pin_connectivity to required with exact rules or not_applicable "
                    "with a review reason. Run `kicad-team electrical --init` to create the "
                    "project-owned contract."
                )
                return (detail,)
            return ()
        pending = pending_sections(contract, project_config=config)
        if pending:
            detail = (
                f"Pending electrical requirements: {', '.join(pending)}. "
                "Complete tests/electrical.json using the electrical quickstart."
            )
            if any(name.startswith("pin_connectivity") for name in pending):
                detail += (
                    " Set pin_connectivity to required with exact rules or to "
                    "not_applicable with a review reason."
                )
                if "pin_connectivity.connector_coverage" in pending:
                    detail += (
                        " Production required mode must set scope to all_reviewed_connector_pins."
                    )
            return (detail,)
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
