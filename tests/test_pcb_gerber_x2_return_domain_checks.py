"""Synthetic bonded-return connectivity checks for exported copper."""

from __future__ import annotations

from types import SimpleNamespace

import pytest

from kicad_tooling.hwrepo.pcb_gerber_x2_ipc356 import Ipc356Contact
from kicad_tooling.hwrepo.pcb_gerber_x2_models import PcbGerberX2NetTieAuthorization
from kicad_tooling.hwrepo.pcb_gerber_x2_return_domain_checks import (
    evaluate_exported_return_domains,
)
from kicad_tooling.hwrepo.pcb_return_path_models import (
    PcbReturnBondRequirement,
    PcbReturnDomainRequirement,
    PcbReturnEndpointRequirement,
)
from tests.pcb_gerber_x2_support import SYNTHETIC_IMAGE

pytestmark = [pytest.mark.design_lint, pytest.mark.pcb_lint, pytest.mark.evidence_lint]

_EVIDENCE = ("a" * 64, "b" * 64)


class _SyntheticGraph:
    def __init__(self) -> None:
        self.parts = tuple(
            SimpleNamespace(
                feature=SimpleNamespace(feature_id=feature, pad=pad),
                layer="F.Cu",
            )
            for feature, pad in (
                ("endpoint-a", "J1.1"),
                ("tie-a", "NT1.1"),
                ("endpoint-b", "J2.1"),
                ("tie-b", "NT1.2"),
            )
        )
        self._roots = (0, 0, 2, 2)
        self._pads = {
            "j1.1": (0,),
            "nt1.1": (1,),
            "j2.1": (2,),
            "nt1.2": (3,),
        }
        self._features = {
            "endpoint-a": (0,),
            "tie-a": (1,),
            "endpoint-b": (2,),
            "tie-b": (3,),
        }

    def root(self, index: int) -> int:
        return self._roots[index]

    def parts_for_pad(self, pad: str) -> tuple[int, ...]:
        return self._pads.get(pad.casefold(), ())

    def parts_for_feature(self, feature_id: str) -> tuple[int, ...]:
        return self._features.get(feature_id, ())


def _authorization() -> PcbGerberX2NetTieAuthorization:
    identity = {
        "project_id": "synthetic",
        "toolchain_id": "kicad-10",
        "project_manifest": {"path": "projects/synthetic/project.json", "sha256": "1" * 64},
        "checks_contract": {
            "path": "projects/synthetic/tests/contract.json",
            "sha256": "2" * 64,
        },
        "toolchains_catalog": {"path": "config/toolchains.json", "sha256": "3" * 64},
    }
    domain = PcbReturnDomainRequirement(
        id="pwm-return",
        basis="Synthetic reviewed bond",
        topology="bonded",
        endpoints=(
            PcbReturnEndpointRequirement(
                pad="J1.1", net="RETURN_A", footprint="Connector_Generic:Conn_01x02"
            ),
            PcbReturnEndpointRequirement(
                pad="J2.1", net="RETURN_B", footprint="Connector_Generic:Conn_01x02"
            ),
        ),
        bonds=(
            PcbReturnBondRequirement(
                reference="NT1",
                footprint="NetTie:NetTie-2",
                pad_groups=(("NT1.1", "NT1.2"),),
            ),
        ),
    )
    return PcbGerberX2NetTieAuthorization(
        project_id="synthetic",
        toolchain_id="kicad-10",
        source_commit="c" * 40,
        project_configuration_identity=identity,
        requirements_sha256="d" * 64,
        board_sha256="e" * 64,
        native_snapshot_sha256="f" * 64,
        native_command_sha256="1" * 64,
        probe_sha256="2" * 64,
        kicad_version="10.0.5",
        image=SYNTHETIC_IMAGE,
        copper_layers=("F.Cu", "B.Cu"),
        authorized_pad_pairs=(("NT1.1", "NT1.2"),),
        authorized_pad_nets=(("NT1.1", "RETURN_A"), ("NT1.2", "RETURN_B")),
        return_domains=(domain,),
    )


def _contacts() -> tuple[Ipc356Contact, ...]:
    return (
        Ipc356Contact("RETURN_A", 1.0, 1.0, "J1.1", False, False),
        Ipc356Contact("RETURN_B", 2.0, 2.0, "J2.1", False, False),
    )


@pytest.mark.design_lint_rule(rule_id="pcb.export_return_domain")
def test_bonded_return_requires_exact_authorized_exported_pad_intersection() -> None:
    authorization = _authorization()
    graph = _SyntheticGraph()

    connected = evaluate_exported_return_domains(
        authorization,
        _contacts(),
        graph,  # type: ignore[arg-type]
        (("tie-a", "tie-b"),),
        _EVIDENCE,
    )
    disconnected = evaluate_exported_return_domains(
        authorization,
        _contacts(),
        graph,  # type: ignore[arg-type]
        (),
        _EVIDENCE,
    )

    assert connected == ()
    assert tuple(item.code for item in disconnected) == (
        "pcb.export_connectivity.return_domain_open",
    )


@pytest.mark.design_lint_rule(rule_id="pcb.export_return_domain")
def test_non_tie_pad_intersection_cannot_satisfy_bonded_return() -> None:
    with pytest.raises(ValueError, match="Authorized Gerber tie pairs need"):
        PcbGerberX2NetTieAuthorization.model_validate(
            {
                **_authorization().model_dump(),
                "authorized_pad_pairs": (("J1.1", "J2.1"),),
            }
        )
