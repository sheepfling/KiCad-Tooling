"""Preserve contradictory native assignments in connectivity views."""

import pytest

from kicad_tooling.hwrepo.netlist_contract_models import NetlistContract
from kicad_tooling.hwrepo.netlist_membership import net_pin_membership

pytestmark = [pytest.mark.design_lint, pytest.mark.evidence_lint, pytest.mark.return_path_lint]


def test_assigned_and_open_pin_is_ambiguous() -> None:
    observed = NetlistContract(
        components={},
        nets={"RETURN": ("J1.1", "J1.2")},
        unconnected_nets={"NC": ("j1.1", "J1.3")},
    )
    rows = net_pin_membership("RETURN", ("J1.1", "J1.2", "J1.3"), observed)
    assert [(row.status, row.observed_nets) for row in rows] == [
        ("AMBIGUOUS", ("RETURN",)),
        ("MATCH", ("RETURN",)),
        ("UNCONNECTED", ()),
    ]


def test_extra_pin_retains_conflicting_native_assignments() -> None:
    observed = NetlistContract(
        components={},
        nets={"RETURN": ("J1.1", "J2.1", "J3.1"), "OTHER": ("J2.1",)},
        unconnected_nets={"NC": ("J3.1",)},
    )
    rows = net_pin_membership("RETURN", ("J1.1",), observed)
    assert [(row.pin, row.status, row.observed_nets) for row in rows] == [
        ("J1.1", "MATCH", ("RETURN",)),
        ("J2.1", "AMBIGUOUS", ("OTHER", "RETURN")),
        ("J3.1", "AMBIGUOUS", ("RETURN",)),
    ]
