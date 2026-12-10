"""Create pending electrical requirements and capture unreviewed input hashes."""

from __future__ import annotations

import os
import tempfile
from pathlib import Path
from uuid import uuid4

from .analysis_state_models import AnalysisPending
from .contract_coach import receipt_directory
from .contracts import read_model, repo_path, write_model
from .electrical import (
    load_analysis,
    model_digest,
    regular_input_bytes,
    selected_config,
)
from .electrical_analysis_contract_models import ElectricalAnalysisContract
from .electrical_report_models import ElectricalInputInventory, ElectricalSetupReport
from .electrical_simulation_cases import simulation_cases
from .project_models import (
    ProjectKind,
    ProjectManifest,
    ProjectTestContract,
)
from .project_source_hashes import hash_project_sources as hashes
from .selection import resolve_project

GUIDE = "docs/workflow/ELECTRICAL_ANALYSIS.md"


def initialize(
    root: Path, project_id: str, ngspice_version: str = "UNREVIEWED"
) -> ElectricalSetupReport:
    """Add only pending requirements; refuse to replace an existing authored contract."""
    root = root.resolve()
    config = selected_config(root, project_id)
    if config.kind not in {ProjectKind.PCB, ProjectKind.SCHEMATIC}:
        raise ValueError("Electrical setup needs an authoritative pcb or schematic project")
    if config.electrical is not None:
        raise ValueError(
            f"Electrical contract already configured: {config.electrical}; edit it or use --capture-inputs"
        )
    project = resolve_project(root, project_id)
    manifest_path = repo_path(root, project.config)
    manifest = read_model(manifest_path, ProjectManifest)
    checks = repo_path(manifest_path.parent, manifest.checks)
    before = regular_input_bytes(checks)
    contract = read_model(checks, ProjectTestContract)
    destination = repo_path(manifest_path.parent, "tests/electrical.json")
    if destination.exists():
        raise ValueError(f"Refusing to overwrite existing electrical requirements: {destination}")
    if destination == checks:
        raise ValueError("The electrical sidecar cannot replace the native test contract")
    starter = ElectricalAnalysisContract(
        project_id=project_id,
        ngspice_version=ngspice_version,
        grounding=AnalysisPending(
            reason="Review every component's required ground pins and domains."
        ),
        pcb_return_paths=AnalysisPending(
            reason=(
                "For PCB projects, identify connector/reference return pads and declare direct, "
                "bonded, or intentionally isolated domains."
            )
        ),
        pin_connectivity=AnalysisPending(
            reason="Review repeated connector pin functions and declare required common or separate nets."
        ),
        i2c_pullups=AnalysisPending(
            reason="Identify each local I2C bus and review whether its fitted pull-up topology needs a local requirement."
        ),
        can_termination=AnalysisPending(
            reason="Identify each CAN bus topology, local or external termination, and required resistor population."
        ),
        usb_c=AnalysisPending(
            reason="Identify USB-C port roles, CC behavior, VBUS/GND pin assignments, and protection requirements."
        ),
        spi=AnalysisPending(
            reason="Map each SPI controller, device, signal pin, chip-select owner, and any declared bridge path."
        ),
        serial_peers=AnalysisPending(
            reason="Review UART TX/RX peer perspective, reference pins, and any level-shifted or external path."
        ),
        digital_peer_voltages=AnalysisPending(
            reason=(
                "For directly connected non-UART digital peers, map exact output/input pins and "
                "review their guaranteed voltage ranges and operating conditions."
            )
        ),
        component_power_ratings=AnalysisPending(
            reason=(
                "For in-scope parts, review exact datasheet power ratings, thermal derating "
                "conditions, and worst-case dissipation sources."
            )
        ),
        connector_contact_ratings=AnalysisPending(
            reason=(
                "For in-scope connector contacts, review exact part identity, pin/function/net "
                "assignments, sourced contact-current limits and conditions, derating, and "
                "maximum per-contact current; record not applicable when no scoped contacts need it."
            )
        ),
        mosfet_stress=AnalysisPending(
            reason=(
                "For in-scope three-pin MOSFETs, review exact drain/gate/source identity, "
                "required operating states, terminal-net potential intervals, and sourced VDS/VGS limits."
            )
        ),
        rs485=AnalysisPending(
            reason="Review RS-485 duplex topology, pair pin maps, endpoint termination, bias, transceiver fail-safe claims, and reference pins."
        ),
        control_inputs=AnalysisPending(
            reason="Review each reset, enable, and boot-strap pin's required local or internal bias, control net, and approved driver set."
        ),
        test_access=AnalysisPending(
            reason=(
                "List each required rail, programming, and factory measurement net with its exact "
                "schematic access pin, or record an explicit reason that access is not required. "
                "Decide separately whether the PCB pad/mask stage applies."
            )
        ),
        power=AnalysisPending(
            reason="Author derated rail/load limits and reviewed startup/steady-state models."
        ),
        power_connectivity=AnalysisPending(
            reason="Map every reviewed rail source group and all budgeted load pins to the schematic nets."
        ),
        high_frequency=AnalysisPending(
            reason="Determine frequency/edge requirements and reviewed AC/transient models."
        ),
    )
    data = starter.model_dump_json(indent=2) + "\n"
    destination.parent.mkdir(parents=True, exist_ok=True)
    temporary: Path | None = None
    created = False
    try:
        with destination.open("x", encoding="utf-8") as stream:
            stream.write(data)
        created = True
        with tempfile.NamedTemporaryFile(
            dir=checks.parent, prefix=".electrical-", delete=False
        ) as stream:
            temporary = Path(stream.name)
        write_model(temporary, contract.model_copy(update={"electrical": "tests/electrical.json"}))
        if regular_input_bytes(checks) != before:
            raise ValueError(
                "Native test contract changed during setup; preserve the edit and retry"
            )
        os.chmod(temporary, checks.stat().st_mode & 0o777)
        os.replace(temporary, checks)
    except BaseException:
        if created and destination.is_file() and destination.read_text(encoding="utf-8") == data:
            destination.unlink()
        raise
    finally:
        if temporary is not None:
            temporary.unlink(missing_ok=True)
    relative = destination.relative_to(root).as_posix()
    return ElectricalSetupReport(
        project_id=project_id,
        contract=relative,
        changed=(relative, checks.relative_to(root).as_posix()),
        next_actions=(
            f"Open {relative}. Pending sections cannot pass verification until reviewed.",
            f"Follow {GUIDE} and templates/electrical/README.md to author requirements and models.",
            (
                f"Capture review inputs with python -B -m kicad_tooling.electrical --project {project_id} "
                "--capture-inputs --model <repository-relative-deck> (repeat --model for includes)."
            ),
            f"Run python -B -m kicad_tooling.template doctor --electrical --project-id {project_id} --format text.",
        ),
    )


def capture_inputs(
    root: Path, project_id: str, models: tuple[str, ...] = (), output: Path | None = None
) -> ElectricalInputInventory:
    """Record actual hashes in ignored output; never replace reviewed contract bindings."""
    root = root.resolve()
    config = selected_config(root, project_id)
    if config.kind not in {ProjectKind.PCB, ProjectKind.SCHEMATIC}:
        raise ValueError("Electrical inputs require a pcb or schematic project")
    project = resolve_project(root, project_id)
    island = repo_path(root, project.config).parent
    current = hashes(root, config.source_roots)
    if set(current) != set(config.required_inputs):
        raise ValueError("Repair the declared design inventory before capturing review inputs")
    names = set(models)
    if not names:
        contract = load_analysis(root, config)
        if contract is not None:
            names.update(name for case in simulation_cases(contract) for name in case.model_sha256)
    model_hashes: dict[str, str] = {}
    for name in sorted(names):
        path = repo_path(root, name)
        if "build" in Path(name).parts:
            raise ValueError(f"Generated build output cannot be a model source: {name}")
        if not path.is_relative_to(island) and name not in config.required_inputs:
            raise ValueError(f"Model must be project-local or a declared shared input: {name}")
        model_hashes[name] = model_digest(path)
    # A receipt must not combine hashes from designs changed midway through capture.
    if hashes(root, config.source_roots) != current or any(
        model_digest(repo_path(root, name)) != value for name, value in model_hashes.items()
    ):
        raise ValueError("Inputs changed during capture; rerun after saving the design")
    directory = receipt_directory(
        root,
        project_id,
        output or (Path("build/electrical-inputs") / f"{project_id}-{uuid4().hex[:12]}"),
    )
    report = ElectricalInputInventory(
        project_id=project_id,
        run_directory=str(directory),
        source_sha256=current,
        model_sha256=model_hashes,
        next_actions=(
            "UNREVIEWED: compare the models, assumptions and circuit mapping with the design.",
            "After review, copy source_sha256 and each case's applicable model_sha256 entries into the contract.",
            "Capture has not changed any approved hashes, limits or review decisions.",
        ),
    )
    write_model(directory / "inputs.json", report)
    return report
