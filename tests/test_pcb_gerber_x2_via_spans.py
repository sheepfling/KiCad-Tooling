"""Synthetic controls for native via-span binding and failure behavior."""

from __future__ import annotations

from dataclasses import replace
from pathlib import Path

import pytest

from kicad_tooling.hwrepo.pcb_gerber_x2_errors import IncompleteGerberEvidence
from kicad_tooling.hwrepo.pcb_gerber_x2_ipc356 import read_ipc356_contacts
from kicad_tooling.hwrepo.pcb_gerber_x2_models import PcbGerberX2NetTieAuthorization
from kicad_tooling.hwrepo.pcb_gerber_x2_topology import evaluate_pcb_gerber_x2_topology
from kicad_tooling.hwrepo.pcb_gerber_x2_via_spans import (
    resolve_native_via_span,
    via_drill_file_function,
)
from tests.pcb_gerber_x2_support import release_inputs_from_fixture

pytestmark = [pytest.mark.design_lint, pytest.mark.pcb_lint, pytest.mark.evidence_lint]

FIXTURE_ROOT = Path(__file__).parent / "fixtures" / "pcb-gerber-topology-4layer"
COPPER_FILES = tuple(
    (layer, FIXTURE_ROOT / f"synthetic-{filename}.gbr")
    for layer, filename in (
        ("F.Cu", "F_Cu"),
        ("In1.Cu", "In1_Cu"),
        ("In2.Cu", "In2_Cu"),
        ("B.Cu", "B_Cu"),
    )
)


def _authorization() -> PcbGerberX2NetTieAuthorization:
    return release_inputs_from_fixture(FIXTURE_ROOT, COPPER_FILES).authorization


def _first_via_contact():
    evidence = read_ipc356_contacts(FIXTURE_ROOT / "board.d356")
    return next(contact for contact in evidence.contacts if contact.is_via)


@pytest.mark.design_lint_rule(rule_id="pcb.export_plated_span")
def test_native_via_span_maps_through_blind_buried_and_micro_transitions() -> None:
    authorization = _authorization()
    contact = _first_via_contact()
    through = resolve_native_via_span(contact, authorization, set())
    assert through.layer_indexes == (0, 1, 2, 3)

    blind_authorization = authorization.model_copy(
        update={
            "native_vias": tuple(
                via.model_copy(update={"end_layer": "In1.Cu", "kind": "blind"})
                for via in authorization.native_vias
            )
        }
    )
    blind = resolve_native_via_span(contact, blind_authorization, set())
    assert blind.layer_indexes == (0, 1)
    assert via_drill_file_function(blind.observation, blind_authorization) == (
        "Plated",
        "1",
        "2",
        "Blind",
    )

    buried_authorization = authorization.model_copy(
        update={
            "native_vias": tuple(
                via.model_copy(
                    update={"start_layer": "In1.Cu", "end_layer": "In2.Cu", "kind": "buried"}
                )
                for via in authorization.native_vias
            )
        }
    )
    buried = resolve_native_via_span(contact, buried_authorization, set())
    assert buried.layer_indexes == (1, 2)
    assert via_drill_file_function(buried.observation, buried_authorization) == (
        "Plated",
        "2",
        "3",
        "Buried",
    )

    micro_authorization = authorization.model_copy(
        update={
            "native_vias": tuple(
                via.model_copy(
                    update={"start_layer": "F.Cu", "end_layer": "In1.Cu", "kind": "micro"}
                )
                for via in authorization.native_vias
            )
        }
    )
    micro = resolve_native_via_span(contact, micro_authorization, set())
    assert micro.layer_indexes == (0, 1)
    assert via_drill_file_function(micro.observation, micro_authorization) == (
        "Plated",
        "1",
        "2",
        "Blind",
    )


@pytest.mark.design_lint_rule(rule_id="pcb.export_plated_span")
@pytest.mark.parametrize(
    ("case", "message"),
    (
        ("missing", "exactly one source-bound native via"),
        ("ambiguous", "exactly one source-bound native via"),
        ("grouped", "Grouped native vias"),
        ("invalid-kind", "blind-via span must reach exactly one board side"),
    ),
    ids=("missing-native-span", "ambiguous-coordinate", "grouped-native-vias", "invalid-kind"),
)
def test_unsupported_or_ambiguous_native_spans_fail_closed(
    case: str,
    message: str,
) -> None:
    authorization = _authorization()
    if case == "missing":
        authorization = authorization.model_copy(update={"native_vias": ()})
    elif case == "ambiguous":
        first = authorization.native_vias[0]
        authorization = authorization.model_copy(
            update={
                "native_vias": (
                    first,
                    authorization.native_vias[1].model_copy(
                        update={"x_nm": first.x_nm, "y_nm": first.y_nm}
                    ),
                )
            }
        )
    elif case == "grouped":
        authorization = authorization.model_copy(
            update={
                "native_vias": tuple(
                    via.model_copy(update={"multiplicity": 2}) for via in authorization.native_vias
                )
            }
        )
    else:
        authorization = authorization.model_copy(
            update={
                "native_vias": tuple(
                    via.model_copy(
                        update={
                            "start_layer": "F.Cu",
                            "end_layer": "B.Cu",
                            "kind": "blind",
                        }
                    )
                    for via in authorization.native_vias
                )
            }
        )

    with pytest.raises(IncompleteGerberEvidence, match=message):
        resolve_native_via_span(_first_via_contact(), authorization, set())


@pytest.mark.design_lint_rule(rule_id="pcb.export_contact_identity")
def test_d356_y_axis_is_normalized_to_native_board_coordinates() -> None:
    contact = _first_via_contact()
    authorization = _authorization()

    span = resolve_native_via_span(contact, authorization, set())

    assert contact.y_mm < 0
    assert authorization.native_vias[0].y_nm > 0
    assert span.observation == authorization.native_vias[0]


@pytest.mark.design_lint_rule(rule_id="pcb.export_plated_span")
def test_missing_partial_stack_drill_file_blocks_topology_evaluation() -> None:
    inputs = release_inputs_from_fixture(FIXTURE_ROOT, COPPER_FILES)
    blind_authorization = inputs.authorization.model_copy(
        update={
            "native_vias": tuple(
                via.model_copy(update={"end_layer": "In1.Cu", "kind": "blind"})
                for via in inputs.authorization.native_vias
            )
        }
    )
    incomplete_inputs = replace(inputs, authorization=blind_authorization)

    with pytest.raises(IncompleteGerberEvidence, match="do not cover every native via transition"):
        evaluate_pcb_gerber_x2_topology(incomplete_inputs)
