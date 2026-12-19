"""An any-of access decision needs one endpoint that passes every stage."""

from pathlib import Path

import pytest

from kicad_tooling.hwrepo.pcb_test_access_models import PcbAccessAnalysis
from kicad_tooling.hwrepo.test_access import evaluate_test_access_checks, pcb_accessibility_checks
from kicad_tooling.hwrepo.test_access_joint import test_access_joint_checks as joint_checks
from tests.test_control_inputs import control_netlist
from tests.test_test_access import access_requirement, probe_access_snapshot

pytestmark = [pytest.mark.design_lint, pytest.mark.pcb_lint, pytest.mark.evidence_lint]


@pytest.mark.parametrize("schematic_match", (False, True))
def test_any_access_requires_same_endpoint_on_schematic_and_board(
    tmp_path: Path, schematic_match: bool
) -> None:
    spec = access_requirement(selection="any")
    decision = spec.decisions[0]
    assert decision.mode == "required"
    first = decision.endpoints[0]
    second = first.model_copy(update={"reference": "J2", "pin": "J2.9"})
    decision = decision.model_copy(update={"endpoints": (first, second)})
    stage = PcbAccessAnalysis(basis="Synthetic access")
    spec = spec.model_copy(update={"decisions": (decision,), "pcb_accessibility": stage})
    observed = control_netlist()
    observed = observed.model_copy(
        update={
            "components": {**observed.components, "J2": observed.components["J1"]},
            "component_symbols": {**observed.component_symbols, "J2": first.symbol},
            "component_pin_numbers": {**observed.component_pin_numbers, "J2": ("9",)},
            "pin_electrical_types": {**observed.pin_electrical_types, "J2.9": "passive"},
            "nets": {**observed.nets, "RESET_N": (*observed.nets["RESET_N"], "J2.9")},
        }
    )
    if not schematic_match:
        observed = observed.model_copy(update={"dnp_components": ("J2",)})
    board = tmp_path / "board.kicad_pcb"
    board.write_text(
        '(kicad_pcb (version 20250114) (net 1 "RESET_N") '
        '(footprint "Connector:Dsub-9_Male" (property "Reference" "J1") '
        '(pad "9" smd rect (layers "F.Cu") (net 1 "RESET_N"))) '
        '(footprint "Connector:Dsub-9_Male" (property "Reference" "J2") '
        '(pad "9" smd rect (layers "F.Cu" "F.Mask") (net 1 "RESET_N"))))',
        encoding="utf-8",
    )
    assert evaluate_test_access_checks(spec, observed)[0].status == "PASS"
    assert pcb_accessibility_checks(spec, stage, board)[0].status == "PASS"
    assert joint_checks(spec, observed, stage, board, None)[0].status == (
        "PASS" if schematic_match else "FAIL"
    )


@pytest.mark.parametrize("probe_matches", (False, True))
def test_any_access_requires_probe_on_same_endpoint(tmp_path: Path, probe_matches: bool) -> None:
    from tests.test_test_access import probe_access_requirement

    spec = probe_access_requirement(approach_side="front")
    decision = spec.decisions[0]
    assert decision.mode == "required"
    first = decision.endpoints[0]
    second = first.model_copy(update={"reference": "J2", "pin": "J2.9"})
    decision = decision.model_copy(update={"selection": "any", "endpoints": (first, second)})
    spec = spec.model_copy(update={"decisions": (decision,)})
    observed = control_netlist()
    observed = observed.model_copy(
        update={
            "components": {**observed.components, "J2": observed.components["J1"]},
            "component_symbols": {**observed.component_symbols, "J2": first.symbol},
            "component_pin_numbers": {**observed.component_pin_numbers, "J2": ("9",)},
            "pin_electrical_types": {**observed.pin_electrical_types, "J2.9": "passive"},
            "nets": {**observed.nets, "RESET_N": (*observed.nets["RESET_N"], "J2.9")},
        }
    )
    board = tmp_path / "board.kicad_pcb"
    board.write_text(
        '(kicad_pcb (version 20250114) (net 1 "RESET_N") '
        '(footprint "Connector:Dsub-9_Male" (property "Reference" "J1") '
        '(pad "9" smd rect (layers "F.Cu" "F.Mask") (net 1 "RESET_N"))) '
        '(footprint "Connector:Dsub-9_Male" (property "Reference" "J2") '
        '(pad "9" smd rect (layers "F.Cu" "F.Mask") (net 1 "RESET_N"))))',
        encoding="utf-8",
    )
    snapshot = probe_access_snapshot(None, None, include_back=False)
    observation = snapshot.access_probe_observations[0]
    snapshot = snapshot.model_copy(
        update={
            "access_probe_observations": (
                observation.model_copy(
                    update={
                        "target_exposed": False,
                        "target_aperture_shape": None,
                        "target_aperture_diameter_nm": None,
                    }
                ),
                observation.model_copy(
                    update={
                        "endpoint": "J2.9",
                        "target_exposed": probe_matches,
                        "target_aperture_shape": "circle" if probe_matches else None,
                        "target_aperture_diameter_nm": 1_000_000 if probe_matches else None,
                    }
                ),
            )
        }
    )
    assert joint_checks(spec, observed, spec.pcb_accessibility, board, snapshot)[0].status == (
        "PASS" if probe_matches else "FAIL"
    )


def test_native_joint_check_defers_probe_but_requires_same_endpoint(tmp_path: Path) -> None:
    from tests.test_test_access import probe_access_requirement

    spec = probe_access_requirement(approach_side="front")
    decision = spec.decisions[0]
    assert decision.mode == "required"
    first = decision.endpoints[0]
    second = first.model_copy(update={"reference": "J2", "pin": "J2.9"})
    decision = decision.model_copy(update={"selection": "any", "endpoints": (first, second)})
    spec = spec.model_copy(update={"decisions": (decision,)})
    observed = control_netlist()
    observed = observed.model_copy(
        update={
            "components": {**observed.components, "J2": observed.components["J1"]},
            "component_symbols": {**observed.component_symbols, "J2": first.symbol},
            "component_pin_numbers": {**observed.component_pin_numbers, "J2": ("9",)},
            "pin_electrical_types": {**observed.pin_electrical_types, "J2.9": "passive"},
            "nets": {**observed.nets, "RESET_N": (*observed.nets["RESET_N"], "J2.9")},
            "dnp_components": ("J2",),
        }
    )
    board = tmp_path / "board.kicad_pcb"
    board.write_text(
        '(kicad_pcb (version 20250114) (net 1 "RESET_N") '
        '(footprint "Connector:Dsub-9_Male" (property "Reference" "J1") '
        '(pad "9" smd rect (layers "F.Cu") (net 1 "RESET_N"))) '
        '(footprint "Connector:Dsub-9_Male" (property "Reference" "J2") '
        '(pad "9" smd rect (layers "F.Cu" "F.Mask") (net 1 "RESET_N"))))',
        encoding="utf-8",
    )
    assert (
        joint_checks(spec, observed, spec.pcb_accessibility, board, None, check_probe=False)[
            0
        ].status
        == "FAIL"
    )
    board.write_text(board.read_text().replace('"F.Cu")', '"F.Cu" "F.Mask")'))
    assert (
        joint_checks(spec, observed, spec.pcb_accessibility, board, None, check_probe=False)[
            0
        ].status
        == "PASS"
    )
    assert joint_checks(spec, observed, spec.pcb_accessibility, board, None)[0].status == "NOT_RUN"


@pytest.mark.parametrize(("selection", "expected"), (("any", "PASS"), ("all", "FAIL")))
def test_probe_constraint_applies_to_authored_alternatives_only(
    selection: str, expected: str
) -> None:
    from kicad_tooling.hwrepo.test_access import pcb_probe_envelope_checks
    from tests.test_test_access import probe_access_requirement

    spec = probe_access_requirement(approach_side="front")
    decision = spec.decisions[0]
    assert decision.mode == "required"
    first = decision.endpoints[0]
    second = first.model_copy(update={"reference": "J2", "pin": "J2.9", "probe_envelope": None})
    decision = decision.model_copy(update={"selection": selection, "endpoints": (first, second)})
    spec = spec.model_copy(update={"decisions": (decision,)})
    snapshot = probe_access_snapshot(None, None, include_back=False)
    observation = snapshot.access_probe_observations[0]
    snapshot = snapshot.model_copy(
        update={
            "access_probe_observations": (
                observation.model_copy(
                    update={
                        "target_exposed": False,
                        "target_aperture_shape": None,
                        "target_aperture_diameter_nm": None,
                    }
                ),
            )
        }
    )
    assert pcb_probe_envelope_checks(spec, snapshot)[0].status == expected
