"""Thermal-via scopes must agree with the board copper stack."""

import pytest
from pydantic import ValidationError

from kicad_tooling.hwrepo.design_lint_policy_models import DesignLintPolicy
from kicad_tooling.hwrepo.pcb_copper_stack_models import PcbCopperStackMap
from kicad_tooling.hwrepo.pcb_protection_path_models import (
    PcbProtectionPathMap,
    PcbProtectionPathRequirement,
)
from kicad_tooling.hwrepo.pcb_return_via_models import PcbReturnViaLimits
from kicad_tooling.hwrepo.pcb_track_width_models import PcbTrackWidthMap, PcbTrackWidthRequirement
from tests.pcb_thermal_via_support import requirement, thermal_map

pytestmark = [pytest.mark.design_lint, pytest.mark.pcb_lint]


def test_thermal_scopes_must_agree_on_board_stack() -> None:
    first = requirement()
    second = requirement(
        requirement_id="second",
        reference="U2",
        pad="U2.1",
        copper_stack=("F.Cu", "In1.Cu", "In2.Cu", "B.Cu"),
    )
    with pytest.raises(ValidationError, match="disagree on the board copper stack"):
        DesignLintPolicy(pcb_thermal_via_map=thermal_map(first, second))


def test_thermal_stack_must_match_explicit_board_stack() -> None:
    thermal = thermal_map(requirement())
    matching = PcbCopperStackMap(basis="Synthetic", copper_layers=("F.Cu", "B.Cu"))
    different = PcbCopperStackMap(
        basis="Synthetic", copper_layers=("F.Cu", "In1.Cu", "In2.Cu", "B.Cu")
    )
    assert DesignLintPolicy(pcb_thermal_via_map=thermal, pcb_copper_stack_map=matching)
    with pytest.raises(ValidationError, match="stack declarations disagree"):
        DesignLintPolicy(pcb_thermal_via_map=thermal, pcb_copper_stack_map=different)


def test_track_scope_must_use_existing_board_layers() -> None:
    stack = PcbCopperStackMap(basis="Synthetic", copper_layers=("F.Cu", "B.Cu"))
    rule = PcbTrackWidthRequirement(
        id="width", basis="Synthetic", net="A", minimum_width_um=250, copper_layers=("In1.Cu",)
    )
    tracks = PcbTrackWidthMap(basis="Synthetic", requirements=(rule,))
    with pytest.raises(ValidationError, match="outside the board stack"):
        DesignLintPolicy(pcb_copper_stack_map=stack, pcb_track_width_map=tracks)
    valid = rule.model_copy(update={"copper_layers": ("F.Cu",)})
    assert DesignLintPolicy(
        pcb_copper_stack_map=stack,
        pcb_track_width_map=PcbTrackWidthMap(basis="Synthetic", requirements=(valid,)),
    )


def test_protection_via_layer_must_exist_on_board() -> None:
    stack = PcbCopperStackMap(basis="Synthetic", copper_layers=("F.Cu", "B.Cu"))
    rule = PcbProtectionPathRequirement(
        id="path",
        connector_reference="J1",
        connector_footprint="Synthetic:Connector",
        connector_signal_pad="J1.1",
        protection_reference="D1",
        protection_footprint="Synthetic:Diode",
        protection_signal_pad="D1.1",
        protection_reference_pad="D1.2",
        signal_net="SIG",
        reference_net="RETURN",
        minimum_reference_vias=1,
        reference_via_radius_um=1000,
        reference_via_layer="In1.Cu",
    )
    with pytest.raises(ValidationError, match="outside the board stack"):
        DesignLintPolicy(
            pcb_copper_stack_map=stack,
            pcb_protection_path_map=PcbProtectionPathMap(basis="Synthetic", requirements=(rule,)),
        )
    valid = rule.model_copy(update={"reference_via_layer": "B.Cu"})
    assert DesignLintPolicy(
        pcb_copper_stack_map=stack,
        pcb_protection_path_map=PcbProtectionPathMap(basis="Synthetic", requirements=(valid,)),
    )


@pytest.mark.parametrize(
    "kind,span",
    (("through", ("F.Cu", "In1.Cu")), ("blind", ("F.Cu", "B.Cu")), ("buried", ("F.Cu", "In1.Cu"))),
)
def test_return_via_kind_must_match_span(kind: str, span: tuple[str, str]) -> None:
    with pytest.raises(ValidationError, match="kind conflicts"):
        PcbReturnViaLimits.model_validate(
            {"basis": "Synthetic", "kind": kind, "layer_span": span, "minimum_count": 1}
        )


def test_return_via_kind_accepts_valid_span() -> None:
    assert PcbReturnViaLimits(
        basis="Synthetic", kind="through", layer_span=("B.Cu", "F.Cu"), minimum_count=1
    )
