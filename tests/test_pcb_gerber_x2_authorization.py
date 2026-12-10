"""Synthetic source and native-evidence controls for Gerber net-tie exemptions."""

from __future__ import annotations

from pathlib import Path
from types import SimpleNamespace

import pytest

from kicad_tooling.hwrepo.pcb_connectivity_observations import PcbNetTieObservation
from kicad_tooling.hwrepo.pcb_gerber_x2_authorization import (
    load_current_gerber_x2_net_tie_authorization,
)
from kicad_tooling.hwrepo.pcb_gerber_x2_feature_geometry import IncompleteGerberEvidence
from kicad_tooling.hwrepo.pcb_return_path_models import (
    PcbReturnBondRequirement,
    PcbReturnPathsAnalysis,
)
from kicad_tooling.hwrepo.project_configuration_identity_models import (
    ProjectConfigurationFileIdentity,
    ProjectConfigurationIdentity,
)
from kicad_tooling.hwrepo.source_state_models import SourceState
from tests.design_lint_fixtures.pcb_return_paths import (
    NET_TIE,
    PROBE,
    endpoint,
    pad,
    snapshot,
)

pytestmark = [pytest.mark.design_lint, pytest.mark.pcb_lint, pytest.mark.evidence_lint]

_DIGEST = "d" * 64


def _requirements() -> PcbReturnPathsAnalysis:
    return PcbReturnPathsAnalysis(
        basis="Synthetic explicit return bond for export authorization",
        domains=(
            {
                "id": "pwm-return",
                "basis": "Synthetic independently authored net tie",
                "topology": "bonded",
                "endpoints": (
                    endpoint("J1.7", "RETURN_A"),
                    endpoint("J2.7", "RETURN_B"),
                ),
                "bonds": (
                    PcbReturnBondRequirement(
                        reference="NT1",
                        footprint=NET_TIE,
                        pad_groups=(("NT1.1", "NT1.2"),),
                    ),
                ),
            },
        ),
    )


def _native_snapshot(*, dnp_tie: bool = False):
    return snapshot(
        (
            pad("J1.7", "RETURN_A", connected=("J1.7", "NT1.1")),
            pad(
                "NT1.1",
                "RETURN_A",
                footprint=NET_TIE,
                dnp=dnp_tie,
                connected=("J1.7", "NT1.1"),
            ),
            pad("J2.7", "RETURN_B", connected=("J2.7", "NT1.2")),
            pad(
                "NT1.2",
                "RETURN_B",
                footprint=NET_TIE,
                dnp=dnp_tie,
                connected=("J2.7", "NT1.2"),
            ),
        ),
        ties=(
            PcbNetTieObservation(
                reference="NT1",
                footprint=NET_TIE,
                dnp=dnp_tie,
                pad_groups=(("NT1.1", "NT1.2"),),
            ),
        ),
        copper_layers=("F.Cu", "B.Cu"),
    )


def _evidence(requirements: PcbReturnPathsAnalysis, *, source_status: str = "CURRENT"):
    return SimpleNamespace(
        source_status=source_status,
        requirements_sha256=_DIGEST,
        contract=SimpleNamespace(pcb_return_paths=requirements),
        analysis=SimpleNamespace(
            project_id="synthetic",
            source=SourceState(commit="a" * 40, clean=True),
            input_sha256={},
            project_configuration_identity=ProjectConfigurationIdentity(
                project_id="synthetic",
                toolchain_id="kicad-10",
                project_manifest=ProjectConfigurationFileIdentity(
                    path="projects/synthetic/project.json", sha256="1" * 64
                ),
                checks_contract=ProjectConfigurationFileIdentity(
                    path="projects/synthetic/tests/contract.json", sha256="2" * 64
                ),
                toolchains_catalog=ProjectConfigurationFileIdentity(
                    path="config/toolchains.json", sha256="3" * 64
                ),
            ),
        ),
        verify=lambda: None,
    )


def _native(snapshot_value):
    return SimpleNamespace(
        native_status="CURRENT",
        snapshot=snapshot_value,
        snapshot_sha256="e" * 64,
        native_command_sha256="f" * 64,
        probe_sha256=PROBE,
    )


def _patch_current_source(monkeypatch: pytest.MonkeyPatch, evidence) -> None:
    config = SimpleNamespace(project_id=evidence.analysis.project_id)
    monkeypatch.setattr(
        "kicad_tooling.hwrepo.pcb_gerber_x2_authorization.capture_source_state",
        lambda root: SimpleNamespace(source=evidence.analysis.source),
    )
    monkeypatch.setattr(
        "kicad_tooling.hwrepo.pcb_gerber_x2_authorization.selected_config",
        lambda root, project_id: config,
    )
    monkeypatch.setattr(
        "kicad_tooling.hwrepo.pcb_gerber_x2_authorization.load_analysis",
        lambda root, selected: evidence.contract,
    )
    monkeypatch.setattr(
        "kicad_tooling.hwrepo.pcb_gerber_x2_authorization.bind_electrical_inputs",
        lambda root, selected, contract, expected, **kwargs: None,
    )


def test_current_requirement_and_fitted_native_tie_authorize_only_exact_pads(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    evidence = _evidence(_requirements())
    native = _native(_native_snapshot())
    _patch_current_source(monkeypatch, evidence)
    monkeypatch.setattr(
        "kicad_tooling.hwrepo.pcb_gerber_x2_authorization.load_electrical_view_evidence",
        lambda root, receipt: evidence,
    )
    monkeypatch.setattr(
        "kicad_tooling.hwrepo.pcb_gerber_x2_authorization.load_pcb_connectivity_evidence",
        lambda current_evidence, config_override: native,
    )
    monkeypatch.setattr(
        "kicad_tooling.hwrepo.pcb_gerber_x2_authorization.capture_project_configuration_by_id",
        lambda root, project_id: SimpleNamespace(
            identity=evidence.analysis.project_configuration_identity,
            require_current=lambda root, label: None,
        ),
    )

    authorization = load_current_gerber_x2_net_tie_authorization(
        tmp_path,
        tmp_path / "electrical.json",
    )

    assert authorization.requirements_sha256 == _DIGEST
    assert authorization.board_sha256 == native.snapshot.board_sha256
    assert authorization.native_pads == native.snapshot.pads
    assert authorization.authorized_pad_pairs == (("NT1.1", "NT1.2"),)
    assert authorization.authorized_pad_nets == (
        ("NT1.1", "RETURN_A"),
        ("NT1.2", "RETURN_B"),
    )
    assert authorization.unmatched_bond_references == ()
    assert authorization.return_domains == _requirements().domains


def test_stale_project_sources_cannot_authorize_net_tie_exemptions(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    evidence = _evidence(_requirements(), source_status="STALE")
    monkeypatch.setattr(
        "kicad_tooling.hwrepo.pcb_gerber_x2_authorization.load_electrical_view_evidence",
        lambda root, receipt: evidence,
    )

    with pytest.raises(IncompleteGerberEvidence, match="Current project source hashes"):
        load_current_gerber_x2_net_tie_authorization(
            tmp_path,
            tmp_path / "electrical.json",
        )


def test_electrical_receipt_from_another_commit_cannot_authorize_net_ties(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    evidence = _evidence(_requirements())
    native = _native(_native_snapshot())
    _patch_current_source(monkeypatch, evidence)
    monkeypatch.setattr(
        "kicad_tooling.hwrepo.pcb_gerber_x2_authorization.load_electrical_view_evidence",
        lambda root, receipt: evidence,
    )
    monkeypatch.setattr(
        "kicad_tooling.hwrepo.pcb_gerber_x2_authorization.load_pcb_connectivity_evidence",
        lambda current_evidence, config_override: native,
    )
    monkeypatch.setattr(
        "kicad_tooling.hwrepo.pcb_gerber_x2_authorization.capture_source_state",
        lambda root: SimpleNamespace(source=SourceState(commit="0" * 40, clean=True)),
    )

    with pytest.raises(IncompleteGerberEvidence, match="different source commit"):
        load_current_gerber_x2_net_tie_authorization(
            tmp_path,
            tmp_path / "electrical.json",
        )


def test_stale_native_snapshot_cannot_authorize_net_tie_exemptions(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    evidence = _evidence(_requirements())
    native = _native(_native_snapshot())
    _patch_current_source(monkeypatch, evidence)
    native.native_status = "STALE"
    monkeypatch.setattr(
        "kicad_tooling.hwrepo.pcb_gerber_x2_authorization.load_electrical_view_evidence",
        lambda root, receipt: evidence,
    )
    monkeypatch.setattr(
        "kicad_tooling.hwrepo.pcb_gerber_x2_authorization.load_pcb_connectivity_evidence",
        lambda current_evidence, config_override: native,
    )
    monkeypatch.setattr(
        "kicad_tooling.hwrepo.pcb_gerber_x2_authorization.capture_project_configuration_by_id",
        lambda root, project_id: SimpleNamespace(
            identity=evidence.analysis.project_configuration_identity,
            require_current=lambda root, label: None,
        ),
    )

    with pytest.raises(IncompleteGerberEvidence, match="Current board, command, probe"):
        load_current_gerber_x2_net_tie_authorization(
            tmp_path,
            tmp_path / "electrical.json",
        )


def test_dnp_native_tie_is_not_authorized_even_when_the_contract_names_it(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    evidence = _evidence(_requirements())
    native = _native(_native_snapshot(dnp_tie=True))
    _patch_current_source(monkeypatch, evidence)
    monkeypatch.setattr(
        "kicad_tooling.hwrepo.pcb_gerber_x2_authorization.load_electrical_view_evidence",
        lambda root, receipt: evidence,
    )
    monkeypatch.setattr(
        "kicad_tooling.hwrepo.pcb_gerber_x2_authorization.load_pcb_connectivity_evidence",
        lambda current_evidence, config_override: native,
    )
    monkeypatch.setattr(
        "kicad_tooling.hwrepo.pcb_gerber_x2_authorization.capture_project_configuration_by_id",
        lambda root, project_id: SimpleNamespace(
            identity=evidence.analysis.project_configuration_identity,
            require_current=lambda root, label: None,
        ),
    )

    authorization = load_current_gerber_x2_net_tie_authorization(
        tmp_path,
        tmp_path / "electrical.json",
    )

    assert authorization.authorized_pad_pairs == ()
    assert authorization.authorized_pad_nets == ()
    assert authorization.unmatched_bond_references == ("NT1",)
