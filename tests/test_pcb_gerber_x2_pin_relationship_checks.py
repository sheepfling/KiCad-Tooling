"""Synthetic PCB pin-relationship checks at native and fabrication boundaries."""

from __future__ import annotations

from typing import Literal

import pytest

from kicad_tooling.hwrepo.pcb_connectivity_observations import PcbPadConnectivityObservation
from kicad_tooling.hwrepo.pcb_gerber_x2_ipc356 import Ipc356Contact
from kicad_tooling.hwrepo.pcb_gerber_x2_models import PcbGerberX2NetTieAuthorization
from kicad_tooling.hwrepo.pcb_gerber_x2_pin_relationship_checks import (
    evaluate_exported_pin_relationships,
)
from kicad_tooling.hwrepo.pcb_gerber_x2_topology_models import PcbGerberX2TopologyFinding
from kicad_tooling.hwrepo.pcb_return_path_models import (
    PcbReturnDomainRequirement,
    PcbReturnEndpointRequirement,
)
from kicad_tooling.hwrepo.pin_connectivity_models import PinRelationshipRule

pytestmark = [pytest.mark.design_lint, pytest.mark.pcb_lint, pytest.mark.evidence_lint]

_EVIDENCE = ("a" * 64, "b" * 64)


def _rule(
    identifier: str,
    topology: Literal["common_net", "separate_nets", "assigned", "unconnected"],
    pins: tuple[str, ...],
    net: str | None = None,
) -> PinRelationshipRule:
    return PinRelationshipRule(
        id=identifier,
        basis=f"Synthetic approved {identifier} relationship",
        topology=topology,
        pins=pins,
        net=net,
    )


def _pad(reference: str, net: str | None) -> PcbPadConnectivityObservation:
    return PcbPadConnectivityObservation(
        pad=reference,
        net=net,
        footprint="Synthetic:Connector",
        dnp=False,
        connected_pads=(reference,),
        connected_zones=(),
        connected_islands=(),
    )


def _authorization(
    *,
    common_second_net: str | None = "VBUS",
    separate_nets: tuple[str | None, str | None] = ("SCL", "SDA"),
    assigned_nets: tuple[str | None, str | None] = ("AUX", "AUX"),
    unconnected_net: str | None = None,
    include_unconnected_pad: bool = True,
) -> PcbGerberX2NetTieAuthorization:
    unconnected_pads = (_pad("J7.1", unconnected_net),) if include_unconnected_pad else ()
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
        image="ghcr.io/kicad/kicad:10.0.5@sha256:" + "a" * 64,
        copper_layers=("F.Cu", "B.Cu"),
        native_pads=(
            _pad("J1.1", "VBUS"),
            _pad("J2.1", common_second_net),
            _pad("J3.1", separate_nets[0]),
            _pad("J4.1", separate_nets[1]),
            _pad("J5.1", assigned_nets[0]),
            _pad("J6.1", assigned_nets[1]),
            *unconnected_pads,
        ),
        pin_relationships=(
            _rule("shared-vbus", "common_net", ("J1.1", "J2.1"), "VBUS"),
            _rule("separate-data", "separate_nets", ("J3.1", "J4.1")),
            _rule("assigned-contacts", "assigned", ("J5.1", "J6.1")),
            _rule("unused-contact", "unconnected", ("J7.1",)),
        ),
    )


def _contacts(
    *,
    missing: tuple[str, ...] = (),
    j2_net: str = "VBUS",
    unconnected_contact_net: str | None = None,
) -> tuple[Ipc356Contact, ...]:
    entries: tuple[tuple[str, str], ...] = (
        ("J1.1", "VBUS"),
        ("J2.1", j2_net),
        ("J3.1", "SCL"),
        ("J4.1", "SDA"),
        ("J5.1", "AUX"),
        ("J6.1", "AUX"),
    )
    if unconnected_contact_net is not None:
        entries = (*entries, ("J7.1", unconnected_contact_net))
    return tuple(
        Ipc356Contact(net, float(index + 1), 1.0, pad, False, False)
        for index, (pad, net) in enumerate(entries)
        if pad not in missing
    )


def _evaluate(
    authorization: PcbGerberX2NetTieAuthorization,
    contacts: tuple[Ipc356Contact, ...],
    *,
    unconnected_pads: tuple[str, ...] = ("J7.1",),
    return_domains_active: bool = False,
) -> tuple[PcbGerberX2TopologyFinding, ...]:
    return evaluate_exported_pin_relationships(
        authorization,
        contacts,
        _EVIDENCE,
        unconnected_pads=unconnected_pads,
        return_domains_active=return_domains_active,
    )


@pytest.mark.design_lint_rule(rule_id="pcb.export_pin_relationship")
def test_all_authored_pin_relationship_topologies_are_quiet_on_matching_exports() -> None:
    first = _evaluate(_authorization(), _contacts())
    second = _evaluate(_authorization(), _contacts())

    assert first == ()
    assert second == first


@pytest.mark.design_lint_rule(rule_id="pcb.export_pin_relationship")
@pytest.mark.parametrize(
    ("authorization", "contacts", "expected_message"),
    (
        (
            _authorization(common_second_net="GND"),
            _contacts(j2_net="GND"),
            "expects one assigned net named VBUS",
        ),
        (
            _authorization(),
            _contacts(missing=("J2.1",)),
            "IPC-D-356 contact is absent",
        ),
        (
            _authorization(separate_nets=("SCL", "SCL")),
            _contacts(),
            "expects a distinct assigned net for each pin",
        ),
        (
            _authorization(),
            _contacts(j2_net="GND"),
            "board net 'VBUS' but exported IPC-D-356 net 'GND'",
        ),
        (
            _authorization(assigned_nets=("AUX", None)),
            _contacts(),
            "expects exactly one assigned net for each pin",
        ),
        (
            _authorization(),
            _contacts(missing=("J5.1",)),
            "IPC-D-356 contact is absent",
        ),
        (
            _authorization(unconnected_net="GND"),
            _contacts(),
            "expects no assigned net for each pin",
        ),
        (
            _authorization(include_unconnected_pad=False),
            _contacts(),
            "expects no assigned net for each pin",
        ),
        (
            _authorization(),
            _contacts(),
            "unconnected-pad record is absent",
        ),
        (
            _authorization(),
            _contacts(unconnected_contact_net="GND"),
            "exported IPC-D-356 contact is present on net 'GND'",
        ),
    ),
)
def test_pin_relationship_mutations_are_localized_and_deterministic(
    authorization: PcbGerberX2NetTieAuthorization,
    contacts: tuple[Ipc356Contact, ...],
    expected_message: str,
) -> None:
    unconnected_pads = () if "unconnected-pad record is absent" in expected_message else ("J7.1",)
    findings = _evaluate(
        authorization,
        contacts,
        unconnected_pads=unconnected_pads,
    )

    assert findings
    assert any(expected_message in item.summary for item in findings)
    assert all(item.severity == "REVIEW" for item in findings)
    assert findings == _evaluate(
        authorization,
        contacts,
        unconnected_pads=unconnected_pads,
    )


@pytest.mark.design_lint_rule(rule_id="pcb.export_pin_relationship")
def test_direct_return_contact_omission_is_deduplicated_when_return_rule_is_active() -> None:
    authorization = _authorization().model_copy(
        update={
            "return_domains": (
                PcbReturnDomainRequirement(
                    id="shared-return",
                    basis="Synthetic explicit return-domain requirement",
                    topology="direct",
                    endpoints=(
                        PcbReturnEndpointRequirement(
                            pad="J1.1", net="VBUS", footprint="Synthetic:Connector"
                        ),
                        PcbReturnEndpointRequirement(
                            pad="J2.1", net="VBUS", footprint="Synthetic:Connector"
                        ),
                    ),
                ),
            )
        }
    )

    omitted_contact = _contacts(missing=("J2.1",))
    generic_findings = _evaluate(authorization, omitted_contact)
    return_rule_findings = _evaluate(
        authorization,
        omitted_contact,
        return_domains_active=True,
    )

    assert generic_findings
    assert return_rule_findings == ()
