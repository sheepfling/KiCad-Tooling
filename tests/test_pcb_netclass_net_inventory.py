"""Review explicit net-class assignments against native net names."""

import json

import pytest

from kicad_tooling.hwrepo.netlist_contract_models import NetlistContract
from kicad_tooling.hwrepo.pcb_netclass_net_inventory import unobserved_netclass_nets

pytestmark = [
    pytest.mark.design_lint,
    pytest.mark.pcb_lint,
    pytest.mark.evidence_lint,
    pytest.mark.design_lint_rule(rule_id="pcb.netclass_assignment_net_unobserved"),
]


def _observed() -> NetlistContract:
    return NetlistContract.model_validate_json(
        '{"components":{"R1":{"value":"1k","footprint":"Synthetic:R"}},'
        '"nets":{"DATA":["R1.1"]},"unconnected_nets":{"unconnected-(R1-Pad2)":["R1.2"]}}'
    )


def _document(assignments: dict[str, list[str]]) -> str:
    return json.dumps({"net_settings": {"netclass_assignments": assignments}})


def test_missing_assignment_net_is_reviewed() -> None:
    (item,) = unobserved_netclass_nets(_document({"OLD": ["Fast", "Default"]}), _observed())
    assert (item.net, item.classes) == ("OLD", ("Default", "Fast"))


def test_native_and_unconnected_names_are_controls() -> None:
    assert not unobserved_netclass_nets(
        _document({"DATA": ["Fast"], "unconnected-(R1-Pad2)": ["Default"]}), _observed()
    )


def test_root_qualified_assignment_matches_native_normalization() -> None:
    assert not unobserved_netclass_nets(_document({"/DATA": ["Fast"]}), _observed())
    (missing,) = unobserved_netclass_nets(_document({"/OLD": ["Fast"]}), _observed())
    assert missing.net == "/OLD"


def test_assignment_order_is_stable() -> None:
    assert unobserved_netclass_nets(_document({"B": ["Y", "X"], "A": ["X"]}), _observed()) == (
        unobserved_netclass_nets(_document({"A": ["X"], "B": ["X", "Y", "X"]}), _observed())
    )
