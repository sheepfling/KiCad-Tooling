"""Guard stable design-lint compatibility and typed entrypoint contracts."""

from __future__ import annotations

import inspect
from typing import get_type_hints

import pytest

from kicad_tooling.hwrepo import design_lint_candidate_aggregation, design_lint_evaluator
from kicad_tooling.hwrepo.design_lint_candidate_inputs import DesignLintCandidateInputs
from kicad_tooling.hwrepo.design_lint_evaluation_types import DesignLintEvaluationRequest

pytestmark = [pytest.mark.design_lint, pytest.mark.architecture]


def test_candidate_scanner_accepts_one_typed_request() -> None:
    scanner = design_lint_candidate_aggregation.scan_candidate_result

    assert tuple(inspect.signature(scanner).parameters) == ("inputs",)
    assert get_type_hints(scanner)["inputs"] is DesignLintCandidateInputs


def test_evaluator_accepts_one_typed_request() -> None:
    evaluator = design_lint_evaluator.evaluate_request

    assert tuple(inspect.signature(evaluator).parameters) == ("request",)
    assert get_type_hints(evaluator)["request"] is DesignLintEvaluationRequest


def test_candidate_compatibility_adapter_keeps_its_parameter_surface() -> None:
    signature = inspect.signature(design_lint_candidate_aggregation.candidates)

    assert tuple(signature.parameters) == ("observed", "catalog", "legacy")
    assert signature.parameters["legacy"].kind is inspect.Parameter.VAR_KEYWORD


def test_evaluator_compatibility_adapter_keeps_its_parameter_surface() -> None:
    signature = inspect.signature(design_lint_evaluator.evaluate)
    expected = (
        "project_id",
        "coach",
        "policy",
        "connector_coverage",
        "schematic_geometry",
        "geometry_coverage",
        "i2c_address_coverage",
        "external_protection_coverage",
        "crystal_network_coverage",
        "regulator_feedback_coverage",
        "signal_divider_coverage",
        "rc_filter_coverage",
        "connector_return_distribution_coverage",
        "pcb_decoupling_coverage",
        "pcb_protection_path_coverage",
        "pcb_track_width_coverage",
        "pcb_switching_loop_coverage",
        "pcb_differential_pair_coverage",
        "stm32_pin_map_coverage",
        "spi_roster",
        "usb_c_port_roster",
        "pcb_reference_plane_coverage",
        "control_input_bias_coverage",
        "i2c_pullup_heuristic_coverage",
        "digital_peer_voltage_context",
        "serial_peer_roster",
        "rs485_peer_reference_context",
        "pcb_signal_path_coverage",
        "pcb_keepout_coverage",
        "pcb_rf_module_antenna_coverage",
        "pcb_touch_pad_clearance_coverage",
        "pcb_component_inventory_coverage",
        "pcb_candidates",
    )

    assert tuple(signature.parameters) == expected
    assert signature.parameters["pcb_candidates"].kind is inspect.Parameter.VAR_KEYWORD
