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
    from kicad_tooling.hwrepo.fuse_bypass_models import FuseBypassScreen

    bypass = FuseBypassScreen(
        maximum_parts=1, maximum_resistance_ohm=1, basis="Synthetic reviewed bypass scope"
    )
    return fuse_spec(fuse_rating().model_copy(update={"clearing": clearing(), "bypass": bypass}))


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


def timed_fuse_requirements():
    from kicad_tooling.hwrepo.fuse_clearing_time_models import FuseClearingTime

    spec = fuse_requirements()
    fuse = spec.requirements[0]
    rating = fuse.fuse_interrupting
    assert rating is not None
    timing = FuseClearingTime(
        minimum_fault_current_a=100,
        maximum_fault_current_a=500,
        curve_minimum_current_a=100,
        curve_maximum_current_a=500,
        maximum_total_clearing_time_s=0.1,
        allowable_fault_duration_s=0.2,
        fault_basis="Synthetic fault range",
        curve_basis="Synthetic total clearing time",
        withstand_basis="Synthetic circuit time limit",
    )
    return spec.model_copy(
        update={
            "requirements": (
                fuse.model_copy(
                    update={
                        "fuse_interrupting": rating.model_copy(update={"clearing_time": timing})
                    }
                ),
            )
        }
    )


@pytest.mark.parametrize("duration,expected", [(0.1, "PASS"), (0.099, "FAIL")])
def test_contact_fault_duration(duration, expected):
    from kicad_tooling.hwrepo.connector_contact_ratings import connector_contact_rating_checks

    spec, observed = coordinated_contacts()
    item = spec.requirements[0].contacts[0]
    limit = withstand().model_copy(
        update={
            "maximum_contact_fault_duration_s": duration,
            "duration_basis": "Synthetic contact time limit",
        }
    )
    entry = spec.requirements[0].model_copy(
        update={"contacts": (item.model_copy(update={"fuse_withstand": limit}),)}
    )
    checks = connector_contact_rating_checks(
        spec.model_copy(update={"requirements": (entry,)}), observed, timed_fuse_requirements()
    )
    assert next(c for c in checks if c.id.endswith("/fuse-duration")).status == expected


def test_contact_duration_requires_fuse_time_scope():
    from kicad_tooling.hwrepo.connector_fuse_withstand import connector_fuse_duration_check

    limit = withstand().model_copy(
        update={
            "maximum_contact_fault_duration_s": 0.1,
            "duration_basis": "Synthetic contact time",
        }
    )
    result = connector_fuse_duration_check(
        limit, fuse_requirements(), fuse_netlist(), "duration", withstand_verified=True
    )
    assert result is not None and result.status == "FAIL"


def test_contact_coordination_rejects_missing_or_bypassed_fuse():
    from kicad_tooling.hwrepo.netlist_contract_models import ComponentContract

    spec = fuse_requirements()
    fuse = spec.requirements[0]
    rating = fuse.fuse_interrupting
    assert rating is not None
    missing = spec.model_copy(
        update={
            "requirements": (
                fuse.model_copy(
                    update={"fuse_interrupting": rating.model_copy(update={"bypass": None})}
                ),
            )
        }
    )
    assert (
        connector_fuse_withstand_check(
            withstand(), "FUSED", missing, fuse_netlist(), "withstand", applicable=True
        ).status
        == "FAIL"
    )
    observed = fuse_netlist()
    bridged = observed.model_copy(
        update={
            "components": {
                **observed.components,
                "R1": ComponentContract(value="0R1", footprint="R:Test"),
            },
            "component_symbols": {**observed.component_symbols, "R1": "Device:R"},
            "component_pin_numbers": {**observed.component_pin_numbers, "R1": ("1", "2")},
            "nets": {"VIN": ("F1.1", "R1.1"), "FUSED": ("F1.2", "R1.2")},
        }
    )
    result = connector_fuse_withstand_check(
        withstand(), "FUSED", spec, bridged, "withstand", applicable=True
    )
    assert result.status == "FAIL"


@pytest.mark.parametrize(
    "maximum_current,energy,expected",
    [(400, 20, "FAIL"), (500, 20, "PASS"), (500, 21, "FAIL")],
)
def test_contact_withstand_requires_complete_clearing_curve(maximum_current, energy, expected):
    from kicad_tooling.hwrepo.fuse_clearing_models import FuseClearingCurveInterval

    spec = fuse_requirements()
    fuse = spec.requirements[0]
    rating = fuse.fuse_interrupting
    assert rating is not None and rating.clearing is not None
    interval = FuseClearingCurveInterval(
        minimum_current_a=100,
        maximum_current_a=maximum_current,
        maximum_total_clearing_a2s=energy,
        basis="Synthetic incomplete curve",
    )
    clearing = rating.clearing.model_copy(update={"curve_intervals": (interval,)})
    fuse = fuse.model_copy(
        update={"fuse_interrupting": rating.model_copy(update={"clearing": clearing})}
    )
    spec = spec.model_copy(update={"requirements": (fuse,)})
    result = connector_fuse_withstand_check(
        withstand(), "FUSED", spec, fuse_netlist(), "withstand", applicable=True
    )
    assert result.status == expected


def test_duration_check_handles_missing_fuse_even_with_verified_flag():
    from kicad_tooling.hwrepo.connector_fuse_withstand import connector_fuse_duration_check

    limit = withstand().model_copy(
        update={
            "maximum_contact_fault_duration_s": 0.1,
            "duration_basis": "Synthetic limit",
            "fuse_requirement_id": "missing",
        }
    )
    result = connector_fuse_duration_check(
        limit, fuse_requirements(), fuse_netlist(), "duration", withstand_verified=True
    )
    assert result is not None and result.status == "FAIL"


@pytest.mark.parametrize(
    "maximum_current,clearing_time,expected",
    [(400, 0.1, "FAIL"), (500, 0.1, "PASS"), (500, 0.11, "FAIL")],
)
def test_contact_duration_requires_complete_time_curve(maximum_current, clearing_time, expected):
    from kicad_tooling.hwrepo.connector_fuse_withstand import connector_fuse_duration_check
    from kicad_tooling.hwrepo.fuse_clearing_time_models import FuseClearingTimeInterval

    spec = timed_fuse_requirements()
    fuse = spec.requirements[0]
    rating = fuse.fuse_interrupting
    assert rating is not None and rating.clearing_time is not None
    interval = FuseClearingTimeInterval(
        minimum_current_a=100,
        maximum_current_a=maximum_current,
        maximum_total_clearing_time_s=clearing_time,
        basis="Synthetic time interval",
    )
    timing = rating.clearing_time.model_copy(update={"curve_intervals": (interval,)})
    updated = fuse.model_copy(
        update={"fuse_interrupting": rating.model_copy(update={"clearing_time": timing})}
    )
    spec = spec.model_copy(update={"requirements": (updated,)})
    limit = withstand().model_copy(
        update={"maximum_contact_fault_duration_s": 0.1, "duration_basis": "Synthetic limit"}
    )
    result = connector_fuse_duration_check(
        limit, spec, fuse_netlist(), "duration", withstand_verified=True
    )
    assert result is not None and result.status == expected
