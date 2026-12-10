"""Guard explicit PCB ownership of native and authored rule candidates."""

from __future__ import annotations

import ast
from dataclasses import fields
from pathlib import Path
from typing import get_type_hints

import pytest

from kicad_tooling.hwrepo.contract_coach_models import ContractCoachReport
from kicad_tooling.hwrepo.design_lint_candidate_inputs import DesignLintCandidateInputs
from kicad_tooling.hwrepo.design_lint_evaluation_types import DesignLintEvaluationPreparation
from kicad_tooling.hwrepo.design_lint_pcb_candidates import (
    PcbCandidateGroupResult,
    scan_pcb_candidate_inputs,
)
from kicad_tooling.hwrepo.design_lint_pcb_drc_candidate_binding import (
    PcbDrcCandidate,
    PcbDrcCandidateSourceIdentity,
    assess_pcb_drc_candidate_sources,
    bind_pcb_drc_candidate_sources,
    pcb_drc_candidate_source_inputs,
)
from kicad_tooling.hwrepo.design_lint_pcb_inputs import (
    PcbCandidateInputs,
    PcbMeasurementCandidateInputs,
    PcbRequirementCandidateInputs,
    PcbThermalViaCandidateInputs,
)
from kicad_tooling.hwrepo.design_lint_pcb_inventory_candidates import (
    scan_pcb_inventory_candidates,
)
from kicad_tooling.hwrepo.design_lint_pcb_measurement_candidates import (
    scan_pcb_measurement_candidates,
)
from kicad_tooling.hwrepo.design_lint_pcb_requirement_candidates import (
    scan_pcb_requirement_candidates,
)
from kicad_tooling.hwrepo.design_lint_rule_models import DesignLintRuleCatalog
from kicad_tooling.hwrepo.design_lint_types import Candidate
from kicad_tooling.hwrepo.stm32_pin_map_models import Stm32PinMapCoverageReport

pytestmark = [pytest.mark.architecture, pytest.mark.design_lint, pytest.mark.pcb_lint]

_ROOT = Path(__file__).parents[1]


def test_scanner_has_no_unowned_additional_candidate_collection() -> None:
    input_names = {item.name for item in fields(DesignLintCandidateInputs)}
    pcb_types = get_type_hints(PcbCandidateInputs)

    assert "additional_candidates" not in input_names
    assert get_type_hints(DesignLintCandidateInputs)["catalog"] is DesignLintRuleCatalog
    assert pcb_types["dru_rule_candidates"] == tuple[Candidate, ...]
    assert pcb_types["native_drc_candidates"] == tuple[Candidate, ...]
    assert pcb_types["measurements"] is PcbMeasurementCandidateInputs
    assert pcb_types["requirements"] is PcbRequirementCandidateInputs
    assert "stm32_pin_map" not in pcb_types
    assert get_type_hints(DesignLintCandidateInputs)["stm32_pin_map_coverage"] == (
        Stm32PinMapCoverageReport | None
    )
    assert get_type_hints(PcbMeasurementCandidateInputs)["thermal_via"] is (
        PcbThermalViaCandidateInputs
    )
    assert get_type_hints(DesignLintEvaluationPreparation)["candidate_inputs"] is (
        DesignLintCandidateInputs
    )


def test_pcb_translators_accept_their_capability_owned_input_groups() -> None:
    assert get_type_hints(scan_pcb_measurement_candidates)["inputs"] is (
        PcbMeasurementCandidateInputs
    )
    assert get_type_hints(scan_pcb_requirement_candidates)["inputs"] is (
        PcbRequirementCandidateInputs
    )
    assert {item.name for item in fields(PcbMeasurementCandidateInputs)} == {
        "decoupling",
        "protection_path",
        "track_width",
        "reference_plane",
        "thermal_via",
    }
    assert {item.name for item in fields(PcbRequirementCandidateInputs)} == {
        "switching_loop",
        "differential_pair",
        "signal_path",
        "keepout",
        "rf_antenna",
        "touch_pad_clearance",
    }


def test_candidate_aggregator_dispatches_pcb_inventory_as_one_theme_route() -> None:
    aggregator_path = _ROOT / "kicad_tooling/hwrepo/design_lint_candidate_aggregation.py"
    aggregator_source = aggregator_path.read_text(encoding="utf-8")
    aggregator_tree = ast.parse(aggregator_source, filename=aggregator_path.as_posix())
    direct_translators = {
        "pcb_component_inventory_candidates",
        "pcb_board_only_footprint_candidates",
        "pcb_required_fitted_reference_candidates",
        "pcb_pad_net_candidates",
    }
    assert not (
        direct_translators
        & {node.id for node in ast.walk(aggregator_tree) if isinstance(node, ast.Name)}
    )
    inventory_path = _ROOT / "kicad_tooling/hwrepo/design_lint_pcb_candidates.py"
    inventory_tree = ast.parse(inventory_path.read_text(encoding="utf-8"))
    routed_translators = {
        node.func.id
        for node in ast.walk(inventory_tree)
        if isinstance(node, ast.Call) and isinstance(node.func, ast.Name)
    }
    assert {
        "scan_pcb_measurement_candidates",
        "scan_pcb_requirement_candidates",
        "scan_pcb_inventory_candidates",
    } <= routed_translators
    assert any(
        isinstance(node, ast.Call)
        and isinstance(node.func, ast.Name)
        and node.func.id == "scan_pcb_inventory_candidates"
        and len(node.args) == 1
        and ast.unparse(node.args[0]) == "inputs.component_inventory"
        for node in ast.walk(inventory_tree)
    )
    assert len(inventory_path.read_text(encoding="utf-8").splitlines()) < 500
    assert (
        get_type_hints(scan_pcb_inventory_candidates)["report"]
        == (get_type_hints(PcbCandidateInputs)["component_inventory"])
    )


def test_candidate_aggregator_routes_complete_pcb_group_to_its_coordinator() -> None:
    aggregator_path = _ROOT / "kicad_tooling/hwrepo/design_lint_candidate_aggregation.py"
    aggregator_source = aggregator_path.read_text(encoding="utf-8")
    aggregator_tree = ast.parse(aggregator_source, filename=aggregator_path.as_posix())
    coordinator_calls = [
        node
        for node in ast.walk(aggregator_tree)
        if isinstance(node, ast.Call)
        and isinstance(node.func, ast.Name)
        and node.func.id == "scan_pcb_candidate_inputs"
    ]

    assert len(coordinator_calls) == 1
    assert [ast.unparse(argument) for argument in coordinator_calls[0].args] == [
        "observed",
        "inputs.pcb",
    ]
    assert "inputs.pcb." not in aggregator_source
    assert get_type_hints(scan_pcb_candidate_inputs)["inputs"] is PcbCandidateInputs
    assert get_type_hints(scan_pcb_candidate_inputs)["return"] is PcbCandidateGroupResult

    coordinator_path = _ROOT / "kicad_tooling/hwrepo/design_lint_pcb_candidates.py"
    coordinator_tree = ast.parse(coordinator_path.read_text(encoding="utf-8"))
    routed_owners = {
        node.func.id
        for node in ast.walk(coordinator_tree)
        if isinstance(node, ast.Call) and isinstance(node.func, ast.Name)
    }
    assert {
        "scan_pcb_measurement_candidates",
        "scan_pcb_requirement_candidates",
        "scan_pcb_inventory_candidates",
        "explicit_thermal_pad_scope_candidates",
    } <= routed_owners


def test_preparation_owns_candidate_groups_and_scanner_consumes_prepared_bundle() -> None:
    candidate_input_path = _ROOT / "kicad_tooling/hwrepo/design_lint_candidate_input_preparation.py"
    candidate_input_tree = ast.parse(
        candidate_input_path.read_text(encoding="utf-8"),
        filename=candidate_input_path.as_posix(),
    )
    candidate_input_calls = [
        node
        for node in ast.walk(candidate_input_tree)
        if isinstance(node, ast.Call)
        and isinstance(node.func, ast.Name)
        and node.func.id == "DesignLintCandidateInputs"
    ]
    assert len(candidate_input_calls) == 1
    assert {keyword.arg for keyword in candidate_input_calls[0].keywords} == {
        item.name for item in fields(DesignLintCandidateInputs)
    }
    assert any(
        keyword.arg == "pcb" and ast.unparse(keyword.value) == "pcb_inputs"
        for keyword in candidate_input_calls[0].keywords
    )

    pcb_preparation_path = _ROOT / "kicad_tooling/hwrepo/design_lint_pcb_evaluation_preparation.py"
    pcb_preparation_tree = ast.parse(
        pcb_preparation_path.read_text(encoding="utf-8"),
        filename=pcb_preparation_path.as_posix(),
    )
    pcb_input_calls = [
        node
        for node in ast.walk(pcb_preparation_tree)
        if isinstance(node, ast.Call)
        and isinstance(node.func, ast.Name)
        and node.func.id == "PcbCandidateInputs"
    ]
    assert len(pcb_input_calls) == 1
    pcb_keywords = {
        keyword.arg: ast.unparse(keyword.value) for keyword in pcb_input_calls[0].keywords
    }
    assert pcb_keywords["dru_rule_candidates"] == "request.dru_rule_candidates"
    assert pcb_keywords["native_drc_candidates"] == "request.native_drc_candidates"

    group_calls = {
        node.func.id: node
        for node in ast.walk(pcb_preparation_tree)
        if isinstance(node, ast.Call)
        and isinstance(node.func, ast.Name)
        and node.func.id in {"PcbMeasurementCandidateInputs", "PcbRequirementCandidateInputs"}
    }
    assert set(group_calls) == {
        "PcbMeasurementCandidateInputs",
        "PcbRequirementCandidateInputs",
    }
    assert {keyword.arg for keyword in group_calls["PcbMeasurementCandidateInputs"].keywords} == {
        item.name for item in fields(PcbMeasurementCandidateInputs)
    }
    assert {keyword.arg for keyword in group_calls["PcbRequirementCandidateInputs"].keywords} == {
        item.name for item in fields(PcbRequirementCandidateInputs)
    }

    candidates_path = _ROOT / "kicad_tooling/hwrepo/design_lint_evaluation_candidates.py"
    candidates_tree = ast.parse(
        candidates_path.read_text(encoding="utf-8"), filename=candidates_path.as_posix()
    )
    scanner_calls = [
        node
        for node in ast.walk(candidates_tree)
        if isinstance(node, ast.Call)
        and isinstance(node.func, ast.Name)
        and node.func.id == "scan_candidate_result"
    ]
    assert any(
        len(call.args) == 1 and ast.unparse(call.args[0]) == "candidate_inputs"
        for call in scanner_calls
    )
    candidate_bindings = {
        node.targets[0].id: node.value
        for node in ast.walk(candidates_tree)
        if isinstance(node, ast.Assign)
        and len(node.targets) == 1
        and isinstance(node.targets[0], ast.Name)
    }
    assert ast.unparse(candidate_bindings["candidate_inputs"]) == "prepared.candidate_inputs"
    assert "DesignLintCandidateInputs" not in candidates_path.read_text(encoding="utf-8")


def test_direct_pcb_drc_sources_are_bound_before_pcb_candidate_translation() -> None:
    owner_path = _ROOT / "kicad_tooling/hwrepo/design_lint_pcb_drc_candidate_binding.py"
    assert len(owner_path.read_text(encoding="utf-8").splitlines()) < 500
    assert (
        get_type_hints(PcbDrcCandidateSourceIdentity)["source_hashes"]
        == get_type_hints(ContractCoachReport)["source_hashes"]
    )
    assert get_type_hints(bind_pcb_drc_candidate_sources)["return"] == tuple[str, ...]
    assert (
        get_type_hints(assess_pcb_drc_candidate_sources)["return"].__name__
        == "PcbDrcCandidateSourceBindingAssessment"
    )
    assert get_type_hints(pcb_drc_candidate_source_inputs)["candidate"] == PcbDrcCandidate

    preparation_path = _ROOT / "kicad_tooling/hwrepo/design_lint_evaluation_preparation.py"
    preparation_tree = ast.parse(
        preparation_path.read_text(encoding="utf-8"), filename=preparation_path.as_posix()
    )
    binding_calls = [
        node
        for node in ast.walk(preparation_tree)
        if isinstance(node, ast.Call)
        and isinstance(node.func, ast.Name)
        and node.func.id == "assess_pcb_drc_candidate_sources"
    ]
    translation_calls = [
        node
        for node in ast.walk(preparation_tree)
        if isinstance(node, ast.Call)
        and isinstance(node.func, ast.Name)
        and node.func.id == "prepare_pcb_evaluation"
    ]

    assert len(binding_calls) == 1
    assert len(translation_calls) == 1
    assert binding_calls[0].lineno < translation_calls[0].lineno

    pcb_preparation_path = _ROOT / "kicad_tooling/hwrepo/design_lint_pcb_evaluation_preparation.py"
    pcb_preparation_tree = ast.parse(
        pcb_preparation_path.read_text(encoding="utf-8"),
        filename=pcb_preparation_path.as_posix(),
    )
    candidate_input_calls = [
        node
        for node in ast.walk(pcb_preparation_tree)
        if isinstance(node, ast.Call)
        and isinstance(node.func, ast.Name)
        and node.func.id == "PcbCandidateInputs"
    ]
    assert len(candidate_input_calls) == 1


def test_drc_status_evidence_has_a_small_model_owner_without_service_imports() -> None:
    owner_path = _ROOT / "kicad_tooling/hwrepo/design_lint_pcb_drc_binding_models.py"
    owner_tree = ast.parse(owner_path.read_text(encoding="utf-8"), filename=owner_path.as_posix())
    assert len(owner_path.read_text(encoding="utf-8").splitlines()) < 500
    assert not any(
        isinstance(node, ast.ImportFrom)
        and node.module
        in {
            "design_lint_pcb_drc_candidate_binding",
            "design_lint_report_status_models",
        }
        for node in owner_tree.body
    )

    status_path = _ROOT / "kicad_tooling/hwrepo/design_lint_report_status_models.py"
    status_tree = ast.parse(
        status_path.read_text(encoding="utf-8"), filename=status_path.as_posix()
    )
    assert any(
        isinstance(node, ast.ImportFrom)
        and node.module == "design_lint_pcb_drc_binding_models"
        and any(alias.name == "PcbDrcCandidateSourceBindingEvidence" for alias in node.names)
        for node in status_tree.body
    )
    assert not any(
        isinstance(node, ast.ImportFrom) and node.module == "design_lint_pcb_drc_candidate_binding"
        for node in status_tree.body
    )
