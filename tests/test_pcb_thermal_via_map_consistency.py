"""Check agreement between authored thermal-via and decoupling maps."""

import pytest
from pydantic import ValidationError

from kicad_tooling.hwrepo.design_lint_policy_models import DesignLintPolicy
from tests.pcb_decoupling_support import mapping
from tests.pcb_decoupling_support import requirement as decoupling_requirement
from tests.pcb_thermal_via_support import requirement as thermal_requirement
from tests.pcb_thermal_via_support import thermal_map

pytestmark = [
    pytest.mark.design_lint,
    pytest.mark.pcb_lint,
    pytest.mark.power_lint,
    pytest.mark.design_lint_rule(rule_id="pcb.thermal_via_coverage"),
]


def test_thermal_via_and_decoupling_shared_identities_agree() -> None:
    decoupling = decoupling_requirement()
    thermal = thermal_requirement(
        reference="U1", pad="U1.2", footprint=decoupling.ic_footprint, net=decoupling.return_net
    )
    assert DesignLintPolicy(
        pcb_decoupling_map=mapping(decoupling), pcb_thermal_via_map=thermal_map(thermal)
    )
    assert DesignLintPolicy(pcb_thermal_via_map=thermal_map(thermal))


@pytest.mark.parametrize(
    ("field", "value", "reason"),
    (("net", "OTHER", "net for U1.2"), ("footprint", "Synthetic:Other", "footprint for U1")),
)
def test_thermal_via_and_decoupling_conflicts_are_rejected(
    field: str, value: str, reason: str
) -> None:
    decoupling = decoupling_requirement()
    thermal = thermal_requirement(
        reference="U1", pad="U1.2", footprint=decoupling.ic_footprint, net=decoupling.return_net
    ).model_copy(update={field: value})
    with pytest.raises(ValidationError, match=reason):
        DesignLintPolicy(
            pcb_decoupling_map=mapping(decoupling), pcb_thermal_via_map=thermal_map(thermal)
        )


def test_shared_thermal_peer_must_agree_with_decoupling_net() -> None:
    decoupling = decoupling_requirement()
    thermal = thermal_requirement(reference="U2", pad="U2.1").model_copy(
        update={
            "net": "OTHER",
            "required_direct_plane_layers": ("B.Cu",),
            "shared_plane_pads": (decoupling.return_pad,),
        }
    )
    with pytest.raises(ValidationError, match="net for"):
        DesignLintPolicy(
            pcb_decoupling_map=mapping(decoupling), pcb_thermal_via_map=thermal_map(thermal)
        )
    valid = thermal.model_copy(update={"net": decoupling.return_net})
    assert DesignLintPolicy(
        pcb_decoupling_map=mapping(decoupling), pcb_thermal_via_map=thermal_map(valid)
    )
