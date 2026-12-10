"""Architecture guards for source-bound design-lint report validation."""

from __future__ import annotations

import ast
import json
from dataclasses import fields, is_dataclass
from inspect import getsource, signature
from pathlib import Path
from typing import cast, get_type_hints

import pytest

from kicad_tooling.hwrepo import design_lint_report_models
from kicad_tooling.hwrepo.connector_coverage_models import ConnectorCoverageReport
from kicad_tooling.hwrepo.design_lint_report_connector_coverage_validation import (
    ConnectorCoverageSourceValidationInput,
    validate_connector_coverage_source,
)
from kicad_tooling.hwrepo.design_lint_report_connector_part_id_peer_validation import (
    validate_connector_part_id_peer_coverage_sources,
)
from kicad_tooling.hwrepo.design_lint_report_i2c_pullup_validation import (
    validate_i2c_pullup_candidate_report_sources,
)
from kicad_tooling.hwrepo.design_lint_report_peer_coverage_validation import (
    PeerCoverageReportContext,
    PeerCoverageValidationInput,
    PeerRuleCoverageEvidence,
    ProtocolPeerReferenceEvidence,
    validate_peer_coverage,
)
from kicad_tooling.hwrepo.design_lint_report_schematic_evidence_validation import (
    SchematicGeometrySourceRowsValidationInput,
    validate_schematic_geometry_source_identity,
    validate_schematic_geometry_source_rows,
)
from kicad_tooling.hwrepo.design_lint_report_stm32_evidence_validation import (
    Stm32ReportEvidenceValidationInput,
    validate_stm32_pin_map_findings,
    validate_stm32_pin_map_source_identity,
)
from tests.lint_architecture_support import has_frozen_slots_dataclass

pytestmark = [pytest.mark.design_lint, pytest.mark.architecture]

REPOSITORY = Path(__file__).resolve().parents[1]
TOOLING = REPOSITORY / "kicad_tooling"
OWNER = TOOLING / "hwrepo" / "design_lint_report_validation_model.py"


def test_report_validation_owners_stay_bounded_by_evidence_scope() -> None:
    owners = {
        "design_lint_report_evidence_validation.py": "validate_source_bound_evidence",
        "design_lint_report_peer_coverage_validation.py": "validate_peer_coverage",
        "design_lint_report_component_named_power_input_validation.py": (
            "validate_component_named_power_input_sources",
        ),
        "design_lint_report_component_peer_open_validation.py": (
            "validate_component_peer_open_sources",
        ),
        "design_lint_report_candidate_validation.py": "validate_report_candidate_projection",
        "design_lint_report_digital_peer_voltage_validation.py": (
            "validate_digital_peer_voltage_findings"
        ),
        "design_lint_report_serial_peer_reference_validation.py": (
            "validate_serial_peer_reference_findings"
        ),
        "design_lint_report_can_peer_reference_validation.py": (
            "validate_can_peer_reference_findings"
        ),
        "design_lint_report_rs485_peer_reference_validation.py": (
            "validate_rs485_peer_reference_findings"
        ),
        "design_lint_report_usb_peer_reference_validation.py": (
            "validate_usb_peer_reference_findings"
        ),
        "design_lint_report_touch_pad_clearance_validation.py": (
            "validate_touch_pad_clearance_findings"
        ),
        "design_lint_report_connector_coverage_validation.py": (
            "validate_connector_peer_pin_coverage",
            "validate_report_connector_coverage_source",
        ),
        "design_lint_report_connector_part_id_peer_validation.py": (
            "validate_connector_part_id_peer_coverage_sources"
        ),
        "design_lint_report_connector_peer_pin_validation.py": (
            "validate_connector_footprint_peer_pin_findings",
            "validate_connector_peer_pin_divergence_findings",
            "validate_connector_generic_all_open_findings",
            "validate_connector_numeric_peer_open_findings",
            "validate_connector_peer_pin_assignment_outlier_findings",
        ),
        "design_lint_report_catalog_validation.py": "validate_catalogued_findings",
        "design_lint_report_schematic_evidence_validation.py": (
            "validate_schematic_geometry_source_identity",
            "validate_schematic_geometry_source_rows",
        ),
        "design_lint_report_i2c_pullup_validation.py": (
            "validate_i2c_pullup_candidate_report_sources",
        ),
        "design_lint_report_power_path_validation.py": "validate_power_path_report_sources",
        "design_lint_report_power_sequence_validation.py": (
            "validate_power_sequence_report_sources",
        ),
        "design_lint_report_stm32_evidence_validation.py": (
            "validate_stm32_pin_map_source_identity",
            "validate_stm32_pin_map_findings",
        ),
    }
    line_ceilings = json.loads(
        (REPOSITORY / "tests" / "python_module_line_ceilings.json").read_text(encoding="utf-8")
    )["ceilings"]
    for name, function_names in owners.items():
        expected_functions = (
            (function_names,) if isinstance(function_names, str) else function_names
        )
        path = TOOLING / "hwrepo" / name
        assert path.is_file(), f"Missing report validation owner: {name}"
        source = path.read_text(encoding="utf-8")
        relative_path = path.relative_to(REPOSITORY).as_posix()
        line_count = len(source.splitlines())
        if relative_path in line_ceilings:
            assert line_count <= line_ceilings[relative_path], (
                f"{relative_path} exceeded its reviewed no-growth ceiling"
            )
        else:
            assert line_count < 500
        tree = ast.parse(source, filename=path.as_posix())
        actual_functions = {
            node.name
            for node in tree.body
            if isinstance(node, (ast.FunctionDef, ast.AsyncFunctionDef))
        }
        assert set(expected_functions) <= actual_functions, (
            f"{expected_functions} must remain owned by {name}"
        )

    assert callable(validate_connector_part_id_peer_coverage_sources)
    report_source = OWNER.read_text(encoding="utf-8")
    assert "validate_report_connector_coverage_source(" in report_source
    assert "validate_digital_peer_voltage_findings(" in report_source
    shared_helpers = {"design_lint_report_candidate_validation.py"}
    delegated_owners = {
        "design_lint_report_serial_peer_reference_validation.py",
        "design_lint_report_can_peer_reference_validation.py",
        "design_lint_report_rs485_peer_reference_validation.py",
        "design_lint_report_usb_peer_reference_validation.py",
        "design_lint_report_touch_pad_clearance_validation.py",
        "design_lint_report_connector_peer_pin_validation.py",
        "design_lint_report_connector_part_id_peer_validation.py",
        "design_lint_report_power_path_validation.py",
        "design_lint_report_power_sequence_validation.py",
        "design_lint_report_power_validation.py",
        "design_lint_report_same_voltage_power_input_validation.py",
        "design_lint_report_component_named_power_input_validation.py",
        "design_lint_report_component_peer_open_validation.py",
    }
    for owner in owners.keys() - shared_helpers:
        if owner in delegated_owners:
            continue
        assert f"from .{owner.removesuffix('.py')} import" in report_source
    evidence_validation_source = (
        TOOLING / "hwrepo" / "design_lint_report_evidence_validation.py"
    ).read_text(encoding="utf-8")
    assert "from .design_lint_report_touch_pad_clearance_validation import" in (
        evidence_validation_source
    )
    assert "from .design_lint_report_power_validation import" in (evidence_validation_source)
    assert "validate_power_report_sources(" in evidence_validation_source
    power_validation_source = (
        TOOLING / "hwrepo" / "design_lint_report_power_validation.py"
    ).read_text(encoding="utf-8")
    assert "validate_power_path_report_sources(" in power_validation_source
    assert "validate_power_sequence_report_sources(" in power_validation_source
    assert "validate_touch_pad_clearance_findings(" in evidence_validation_source
    connector_coverage_validation_source = (
        TOOLING / "hwrepo" / "design_lint_report_connector_coverage_validation.py"
    ).read_text(encoding="utf-8")
    assert "from .design_lint_report_connector_peer_pin_validation import" in (
        connector_coverage_validation_source
    )
    assert "from .design_lint_report_connector_part_id_peer_validation import" in (
        connector_coverage_validation_source
    )
    candidate_validation_source = (
        TOOLING / "hwrepo" / "design_lint_report_digital_peer_voltage_validation.py"
    ).read_text(encoding="utf-8")
    assert "from .design_lint_report_candidate_validation import" in candidate_validation_source
    peer_coverage_source = (
        TOOLING / "hwrepo" / "design_lint_report_peer_coverage_validation.py"
    ).read_text(encoding="utf-8")
    assert "from .design_lint_report_serial_peer_reference_validation import" in (
        peer_coverage_source
    )
    assert "from .design_lint_report_can_peer_reference_validation import" in (peer_coverage_source)
    assert "from .design_lint_report_rs485_peer_reference_validation import" in (
        peer_coverage_source
    )
    assert "from .design_lint_report_usb_peer_reference_validation import" in (peer_coverage_source)
    assert "from .design_lint_report_component_named_power_input_validation import" in (
        peer_coverage_source
    )
    assert "from .design_lint_report_component_peer_open_validation import" in (
        peer_coverage_source
    )
    serial_peer_validation_source = (
        TOOLING / "hwrepo" / "design_lint_report_serial_peer_reference_validation.py"
    ).read_text(encoding="utf-8")
    assert "from .design_lint_report_candidate_validation import" in (serial_peer_validation_source)

    schematic_owner = (
        TOOLING / "hwrepo" / "design_lint_report_schematic_evidence_validation.py"
    ).read_text(encoding="utf-8")
    assert "from .schematic_geometry_source import source_tree_sha256" in schematic_owner
    assert "source_tree_sha256" not in report_source
    assert "validate_schematic_geometry_source_identity(" in report_source
    assert "validate_i2c_pullup_candidate_report_sources(" in report_source
    assert tuple(signature(validate_i2c_pullup_candidate_report_sources).parameters) == ("inputs",)
    assert tuple(signature(validate_schematic_geometry_source_identity).parameters) == (
        "coverage",
        "source_hashes",
        "report_netlist_sha256",
    )
    assert "validate_stm32_pin_map_source_identity(" in report_source
    assert "validate_stm32_pin_map_findings(" in report_source
    stm32_owner = (
        TOOLING / "hwrepo" / "design_lint_report_stm32_evidence_validation.py"
    ).read_text(encoding="utf-8")
    assert "Stm32ReportEvidenceValidationInput" in stm32_owner


def test_stm32_report_evidence_uses_one_typed_validation_input() -> None:
    parameters = signature(validate_stm32_pin_map_source_identity).parameters
    assert tuple(parameters) == ("inputs",)
    assert get_type_hints(validate_stm32_pin_map_source_identity)["inputs"] is (
        Stm32ReportEvidenceValidationInput
    )
    assert tuple(signature(validate_stm32_pin_map_findings).parameters) == ("inputs",)
    assert get_type_hints(validate_stm32_pin_map_findings)["inputs"] is (
        Stm32ReportEvidenceValidationInput
    )
    assert tuple(field.name for field in fields(Stm32ReportEvidenceValidationInput)) == (
        "coverage",
        "source_hashes",
        "report_netlist_sha256",
        "findings",
        "findings_complete",
        "require_candidate_projection",
    )
    assert has_frozen_slots_dataclass(Stm32ReportEvidenceValidationInput)
    assert "stm32_candidates(inputs.coverage)" in (
        TOOLING / "hwrepo" / "design_lint_report_stm32_evidence_validation.py"
    ).read_text(encoding="utf-8")


def test_schematic_geometry_source_rows_use_bounded_typed_replay_owners() -> None:
    model_path = TOOLING / "hwrepo" / "schematic_geometry_report_source_models.py"
    projection_path = TOOLING / "hwrepo" / "schematic_geometry_report_source_projection.py"
    source = projection_path.read_text(encoding="utf-8")
    validator = (
        TOOLING / "hwrepo" / "design_lint_report_schematic_evidence_validation.py"
    ).read_text(encoding="utf-8")

    assert len(model_path.read_text(encoding="utf-8").splitlines()) < 500
    assert len(source.splitlines()) < 500
    assert "def capture_schematic_geometry_report_source(" in source
    assert "def restore_schematic_geometry_scan(" in source
    assert "schematic_geometry_candidates(restore_schematic_geometry_scan(source))" in validator
    assert "validate_report_candidate_projection(" in validator
    assert has_frozen_slots_dataclass(SchematicGeometrySourceRowsValidationInput)
    assert get_type_hints(validate_schematic_geometry_source_rows)["inputs"] is (
        SchematicGeometrySourceRowsValidationInput
    )
    assert "schematic_geometry_source" in design_lint_report_models.DesignLintReport.model_fields


def test_connector_source_validation_uses_one_typed_input() -> None:
    parameters = signature(validate_connector_coverage_source).parameters
    assert tuple(parameters) == ("inputs",)
    assert get_type_hints(validate_connector_coverage_source)["inputs"] is (
        ConnectorCoverageSourceValidationInput
    )
    assert tuple(field.name for field in fields(ConnectorCoverageSourceValidationInput)) == (
        "netlist_sha256",
        "connector_coverage",
        "project_manifest_sha256",
        "require_project_manifest_identity",
    )
    assert is_dataclass(ConnectorCoverageSourceValidationInput)
    assert has_frozen_slots_dataclass(ConnectorCoverageSourceValidationInput)
    assert "__slots__" in ConnectorCoverageSourceValidationInput.__dict__


def test_connector_catalog_use_semantics_belong_to_coverage_owner() -> None:
    model_source = getsource(ConnectorCoverageReport)
    resolver_source = (TOOLING / "hwrepo" / "design_lint_component_coverage.py").read_text(
        encoding="utf-8"
    )
    assert "def uses_interface_catalog(self) -> bool:" in model_source
    assert "if coverage.uses_interface_catalog:" in resolver_source
    assert "_connector_coverage_uses_interface_catalog" not in resolver_source


def test_peer_coverage_uses_typed_report_and_protocol_routes() -> None:
    parameters = signature(validate_peer_coverage).parameters
    assert tuple(parameters) == ("inputs",)
    assert get_type_hints(validate_peer_coverage)["inputs"] is PeerCoverageValidationInput

    expected_fields = {
        PeerCoverageReportContext: (
            "netlist_sha256",
            "findings",
            "findings_complete",
        ),
        PeerRuleCoverageEvidence: ("component_peer_pin",),
        ProtocolPeerReferenceEvidence: ("usb", "serial", "i2c", "spi", "can", "rs485"),
        PeerCoverageValidationInput: (
            "report_context",
            "rule_coverage",
            "protocol_references",
            "require_usb_candidate_sources",
            "require_serial_candidate_sources",
            "require_i2c_candidate_sources",
            "require_spi_candidate_sources",
            "require_can_candidate_sources",
            "require_rs485_candidate_sources",
            "component_peer_pin_source_schema_version",
            "require_component_assignment_outlier_sources",
            "require_component_power_input_divergence_sources",
            "require_component_unconnected_sources",
        ),
    }
    for model, names in expected_fields.items():
        assert is_dataclass(model)
        assert tuple(item.name for item in fields(model)) == names
        assert has_frozen_slots_dataclass(cast(type[object], model))
        assert "__slots__" in model.__dict__

    report_tree = ast.parse(OWNER.read_text(encoding="utf-8"), filename=OWNER.as_posix())
    calls = [
        node
        for node in ast.walk(report_tree)
        if isinstance(node, ast.Call)
        and isinstance(node.func, ast.Name)
        and node.func.id == "validate_peer_coverage"
    ]
    assert len(calls) == 1
    assert len(calls[0].args) == 1
    assert not calls[0].keywords
    assert isinstance(calls[0].args[0], ast.Call)
    assert isinstance(calls[0].args[0].func, ast.Name)
    assert calls[0].args[0].func.id == "PeerCoverageValidationInput"
