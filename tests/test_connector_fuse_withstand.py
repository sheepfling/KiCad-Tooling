"""Contact withstand requires a verified, scoped, directly mapped fuse."""

import pytest

from kicad_tooling.hwrepo.connector_fuse_withstand import (
    ConnectorFuseWithstand,
    connector_fuse_withstand_check,
)
from tests.test_fuse_clearing import clearing
from tests.test_fuse_interrupting import fuse_netlist, fuse_rating, fuse_spec

pytestmark = [pytest.mark.design_lint, pytest.mark.connector_lint, pytest.mark.power_lint]


def fuse_requirements():
    return fuse_spec(fuse_rating().model_copy(update={"clearing": clearing()}))


def withstand():
    return ConnectorFuseWithstand(
        fuse_requirement_id="input-fuse",
        fuse_terminal_pin="F1.2",
        minimum_contact_withstand_a2s=20,
        minimum_fault_current_a=100,
        maximum_fault_current_a=500,
        basis="Synthetic contact withstand",
        fault_path_basis="Synthetic fault current flows through this series fuse",
    )


@pytest.mark.parametrize(
    "changes,net,expected",
    [
        ({}, "FUSED", "PASS"),
        ({"minimum_contact_withstand_a2s": 19}, "FUSED", "FAIL"),
        ({}, "OTHER", "FAIL"),
        ({"fuse_terminal_pin": "F1.1"}, "FUSED", "FAIL"),
        ({"fuse_requirement_id": "missing"}, "FUSED", "FAIL"),
        ({"minimum_fault_current_a": 99}, "FUSED", "FAIL"),
        ({"maximum_fault_current_a": 501}, "FUSED", "FAIL"),
    ],
)
def test_fuse_contact_withstand(changes, net, expected):
    result = connector_fuse_withstand_check(
        withstand().model_copy(update=changes),
        net,
        fuse_requirements(),
        fuse_netlist(),
        "withstand",
        applicable=True,
    )
    assert result.status == expected


def test_fuse_contact_requires_native_fitted_fuse():
    observed = fuse_netlist().model_copy(update={"dnp_components": ("F1",)})
    result = connector_fuse_withstand_check(
        withstand(), "FUSED", fuse_requirements(), observed, "withstand", applicable=True
    )
    assert result.status == "FAIL"


def coordinated_contacts():
    from tests.test_connector_contact_ratings import contact, netlist, requirement

    item = contact(expected_net="FUSED").model_copy(update={"fuse_withstand": withstand()})
    spec = requirement(contacts=(item,))
    connector = netlist()
    fuse = fuse_netlist()
    observed = connector.model_copy(
        update={
            "components": {**connector.components, **fuse.components},
            "component_symbols": {**connector.component_symbols, **fuse.component_symbols},
            "component_pin_numbers": {
                **connector.component_pin_numbers,
                **fuse.component_pin_numbers,
            },
            "nets": {"FUSED": ("J1.1", "F1.2"), "GND": ("J1.2",), "VIN": ("F1.1",)},
        }
    )
    return spec, observed


def test_contact_fuse_check_is_integrated_and_fails_closed():
    from kicad_tooling.hwrepo.connector_contact_ratings import connector_contact_rating_checks

    spec, observed = coordinated_contacts()
    check_id = "connector-contact-rating/host-connector/contact-vbus-contact/fuse-withstand"
    assert (
        next(
            c
            for c in connector_contact_rating_checks(spec, observed, fuse_requirements())
            if c.id == check_id
        ).status
        == "PASS"
    )
    assert (
        next(c for c in connector_contact_rating_checks(spec, observed) if c.id == check_id).status
        == "FAIL"
    )
