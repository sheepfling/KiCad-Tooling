"""Bind Gerber net-tie exemptions to current project and native PCB evidence."""

from __future__ import annotations

from pathlib import Path

from .electrical import bind_electrical_inputs, load_analysis, selected_config
from .electrical_view_evidence import load_electrical_view_evidence
from .evidence import capture_source_state, require_source_state_capture
from .pcb_connectivity_evidence import load_pcb_connectivity_evidence
from .pcb_connectivity_observations import PcbPadConnectivityObservation
from .pcb_gerber_x2_feature_geometry import IncompleteGerberEvidence
from .pcb_gerber_x2_models import PcbGerberX2NetTieAuthorization
from .pcb_return_path_checks import pcb_return_path_checks
from .pcb_return_path_models import PcbReturnPathsAnalysis
from .pin_connectivity_models import PinConnectivityAnalysis
from .project_configuration_sources import capture_project_configuration_by_id
from .project_models import ProjectConfig


def _authorized_pairs_for_bond(
    groups: tuple[tuple[str, ...], ...],
    pads_by_reference: dict[str, PcbPadConnectivityObservation],
) -> tuple[tuple[tuple[str, str], ...], tuple[tuple[str, str], ...], bool]:
    pairs: set[tuple[str, str]] = set()
    pad_nets: dict[str, str] = {}
    incomplete_group = False
    for group in groups:
        observed = [pads_by_reference.get(pad.casefold()) for pad in group]
        if any(pad is None or pad.net is None for pad in observed):
            incomplete_group = True
            continue
        members = [pad for pad in observed if pad is not None]
        for pad in members:
            if pad.net is not None:
                pad_nets[pad.pad] = pad.net
        for left_index, left in enumerate(members):
            if left.net is None:
                continue
            for right in members[left_index + 1 :]:
                if right.net is None or left.net.casefold() == right.net.casefold():
                    continue
                pair = (left.pad, right.pad)
                pairs.add(pair if pair[0].casefold() < pair[1].casefold() else (pair[1], pair[0]))
    if not pairs:
        return (), (), True
    return (
        tuple(sorted(pairs, key=lambda pair: (pair[0].casefold(), pair[1].casefold()))),
        tuple(sorted(pad_nets.items(), key=lambda item: item[0].casefold())),
        incomplete_group,
    )


def load_current_gerber_x2_net_tie_authorization(
    root: Path,
    receipt: Path,
    *,
    config_override: ProjectConfig | None = None,
) -> PcbGerberX2NetTieAuthorization:
    """Authorize exact tie pads proven by current requirements and board evidence.

    Missing, stale, or unsupported requirements/native evidence raises
    IncompleteGerberEvidence. A declared bond that does not match a fitted native
    tie grants no pad exemptions.
    """
    try:
        evidence = load_electrical_view_evidence(root.resolve(), receipt)
    except (OSError, TypeError, ValueError) as exc:
        raise IncompleteGerberEvidence(
            f"Current electrical requirements evidence is unavailable: {exc}"
        ) from exc
    if evidence.source_status != "CURRENT":
        raise IncompleteGerberEvidence(
            "Current project source hashes are required for Gerber net-tie authorization"
        )
    requirements = evidence.contract.pcb_return_paths
    if not isinstance(requirements, PcbReturnPathsAnalysis):
        raise IncompleteGerberEvidence(
            "Explicit PCB return-bond requirements are required for Gerber tie authorization"
        )
    try:
        config = config_override or selected_config(root, evidence.analysis.project_id)
        authored_contract = load_analysis(root, config)
        if authored_contract is None or authored_contract != evidence.contract:
            raise ValueError(
                "Electrical receipt requirements differ from the current project-authored contract"
            )
        bind_electrical_inputs(
            root,
            config,
            authored_contract,
            evidence.analysis.input_sha256,
            mismatch_message="Electrical receipt inputs differ from current project sources",
        )
    except (OSError, TypeError, ValueError) as exc:
        raise IncompleteGerberEvidence(
            f"Current project-authored electrical requirements are unavailable: {exc}"
        ) from exc
    try:
        native = load_pcb_connectivity_evidence(evidence, config)
    except (OSError, TypeError, ValueError) as exc:
        raise IncompleteGerberEvidence(
            f"Current native PCB connectivity evidence is unavailable: {exc}"
        ) from exc
    snapshot = native.snapshot
    source = evidence.analysis.source
    configuration_identity = evidence.analysis.project_configuration_identity
    if (
        native.native_status != "CURRENT"
        or snapshot is None
        or native.snapshot_sha256 is None
        or native.native_command_sha256 is None
        or native.probe_sha256 is None
        or source is None
        or not source.clean
        or source.commit is None
        or configuration_identity is None
        or configuration_identity.project_id != evidence.analysis.project_id
    ):
        raise IncompleteGerberEvidence(
            "Current board, command, probe, source, configuration, and PCB snapshot evidence are required"
        )
    current_source = require_source_state_capture(
        capture_source_state(root),
        purpose="Current committed source is unavailable for Gerber tie authorization",
    )
    if current_source != source:
        raise IncompleteGerberEvidence(
            "Electrical analysis was captured from a different source commit or checkout"
        )
    if (
        len(snapshot.copper_layers) < 2
        or snapshot.copper_layers[0].casefold() != "f.cu"
        or snapshot.copper_layers[-1].casefold() != "b.cu"
    ):
        raise IncompleteGerberEvidence(
            "Current native PCB evidence must declare its ordered copper layer stack"
        )
    try:
        configuration = capture_project_configuration_by_id(root, evidence.analysis.project_id)
    except (OSError, TypeError, ValueError) as exc:
        raise IncompleteGerberEvidence(
            f"Current project configuration is unavailable for Gerber tie authorization: {exc}"
        ) from exc
    if configuration.identity != configuration_identity:
        raise IncompleteGerberEvidence(
            "Electrical analysis configuration identity differs from current project inputs"
        )

    checks = pcb_return_path_checks(
        requirements,
        snapshot,
        board_sha256=snapshot.board_sha256,
        kicad_version=snapshot.kicad_version,
        image=snapshot.image,
        probe_sha256=snapshot.probe_sha256,
    )
    provenance = tuple(item for item in checks if item.id.startswith("pcb-return-paths/evidence/"))
    if not provenance or any(item.status != "PASS" for item in provenance):
        raise IncompleteGerberEvidence(
            "Native PCB provenance checks did not establish current Gerber tie evidence"
        )

    pads_by_reference = {item.pad.casefold(): item for item in snapshot.pads}
    statuses = {item.id: item.status for item in checks}
    authorized_pairs: set[tuple[str, str]] = set()
    authorized_pad_nets: dict[str, str] = {}
    unmatched_bonds: set[str] = set()
    for domain in requirements.domains:
        for bond in domain.bonds:
            check_id = f"pcb-return-paths/{domain.id}/bond/{bond.reference}"
            if statuses.get(check_id) != "PASS":
                unmatched_bonds.add(bond.reference)
                continue
            pairs, pad_nets, incomplete_group = _authorized_pairs_for_bond(
                bond.pad_groups,
                pads_by_reference,
            )
            if incomplete_group:
                unmatched_bonds.add(bond.reference)
            if not pairs:
                unmatched_bonds.add(bond.reference)
                continue
            authorized_pairs.update(pairs)
            authorized_pad_nets.update(pad_nets)

    try:
        evidence.verify()
        configuration.require_current(root, label="Gerber tie authorization configuration")
        current_native = load_pcb_connectivity_evidence(evidence, config)
        end_source = require_source_state_capture(
            capture_source_state(root),
            purpose="Current committed source became unavailable during Gerber tie authorization",
        )
    except (OSError, TypeError, ValueError) as exc:
        raise IncompleteGerberEvidence(
            f"Project or native PCB evidence changed during authorization: {exc}"
        ) from exc
    if (
        current_native.native_status != "CURRENT"
        or current_native.snapshot_sha256 != native.snapshot_sha256
        or current_native.native_command_sha256 != native.native_command_sha256
        or current_native.probe_sha256 != native.probe_sha256
        or end_source != current_source
    ):
        raise IncompleteGerberEvidence(
            "Project or native PCB evidence changed during authorization"
        )

    return PcbGerberX2NetTieAuthorization(
        project_id=evidence.analysis.project_id,
        toolchain_id=configuration_identity.toolchain_id,
        source_commit=source.commit,
        project_configuration_identity=configuration_identity,
        requirements_sha256=evidence.requirements_sha256,
        board_sha256=snapshot.board_sha256,
        native_snapshot_sha256=native.snapshot_sha256,
        native_command_sha256=native.native_command_sha256,
        probe_sha256=native.probe_sha256,
        kicad_version=snapshot.kicad_version,
        image=snapshot.image,
        copper_layers=snapshot.copper_layers,
        native_vias=snapshot.vias,
        native_pads=snapshot.pads,
        authorized_pad_pairs=tuple(
            sorted(authorized_pairs, key=lambda pair: (pair[0].casefold(), pair[1].casefold()))
        ),
        authorized_pad_nets=tuple(
            sorted(authorized_pad_nets.items(), key=lambda item: item[0].casefold())
        ),
        unmatched_bond_references=tuple(sorted(unmatched_bonds, key=str.casefold)),
        return_domains=requirements.domains,
        pin_relationships=(
            evidence.contract.pin_connectivity.rules
            if isinstance(evidence.contract.pin_connectivity, PinConnectivityAnalysis)
            else ()
        ),
    )
