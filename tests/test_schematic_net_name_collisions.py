"""Review near-identical native net names without joining electrical nets."""

import pytest

from kicad_tooling.hwrepo.netlist_contract_models import ComponentContract, NetlistContract
from kicad_tooling.hwrepo.schematic_net_name_collisions import (
    schematic_net_name_collision_candidates,
)

pytestmark = [pytest.mark.design_lint, pytest.mark.schematic_lint]


def net_name_collision_fixture() -> NetlistContract:
    return NetlistContract(
        components={f"U{i}": ComponentContract(value="Synthetic", footprint="") for i in (1, 2)},
        nets={"RETURN": ("U1.1",), "return": ("U2.1",)},
    )


def test_distinct_case_only_net_names_require_review() -> None:
    (finding,) = schematic_net_name_collision_candidates(net_name_collision_fixture())
    assert finding.rule_id == "schematic.net_name_spelling_collision"
    assert finding.evidence == {"net:RETURN": ("U1.1",), "net:return": ("U2.1",)}
    assert "intentional" in finding.message


def test_distinct_names_and_native_open_sentinels_are_quiet() -> None:
    observed = net_name_collision_fixture().model_copy(
        update={
            "nets": {
                "RETURN_A": ("U1.1",),
                "RETURN_B": ("U2.1",),
                "unconnected-(U1-Pad1)": ("U1.1",),
                "UNCONNECTED-(U1-PAD1)": ("U1.1",),
            }
        }
    )
    assert not schematic_net_name_collision_candidates(observed)


def test_collision_order_is_stable() -> None:
    observed = net_name_collision_fixture()
    reversed_nets = dict(reversed(tuple(observed.nets.items())))
    assert schematic_net_name_collision_candidates(observed) == (
        schematic_net_name_collision_candidates(observed.model_copy(update={"nets": reversed_nets}))
    )
