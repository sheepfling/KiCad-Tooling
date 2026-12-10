"""Guard theme ownership for peer coverage adapters and model imports."""

from __future__ import annotations

import ast
from dataclasses import fields
from types import MappingProxyType
from typing import get_type_hints

import pytest

from kicad_tooling.hwrepo.design_lint_evaluation_types import DesignLintEvaluationRequest
from kicad_tooling.hwrepo.design_lint_peer_evaluation import (
    PeerDesignLintScanInputs,
    scan_peer_design_lint_evidence,
)
from tests.lint_architecture_support import (
    HWREPO,
    IMPLEMENTATION_MAX_LINES,
)
from tests.lint_architecture_support import (
    line_count as _line_count,
)

pytestmark = [
    pytest.mark.design_lint,
    pytest.mark.component_lint,
    pytest.mark.interface_lint,
    pytest.mark.architecture,
]

INTERFACE_COVERAGE_MODEL_OWNERS = MappingProxyType(
    {
        "component_peer_pin_models.py": (
            "ComponentPeerPinRuleCoverage",
            "ComponentPeerPinObservedAssignmentSource",
            "ComponentPeerUnconnectedPinSource",
        ),
        "component_peer_pin_open_report_models.py": (
            "ComponentPeerOpenAssignmentSource",
            "ComponentPeerOpenAnchorSource",
            "ComponentPeerOpenReportSource",
        ),
        "component_peer_pin_source_types.py": (
            "PeerPinComponentIdentity",
            "PeerPinSharedAnchor",
        ),
        "component_peer_pin_source_models.py": ("ComponentPeerPinIdentitySource",),
        "component_named_power_input_report_models.py": (
            "NamedPowerInputAssignmentSource",
            "NamedPowerInputPeerSource",
        ),
        "connector_peer_pin_models.py": ("ConnectorPeerPinHeuristicCoverage",),
        "connector_footprint_peer_coverage_models.py": ("ConnectorFootprintPeerPinCoverage",),
        "connector_part_id_peer_models.py": ("ConnectorPartIdPeerPinCoverage",),
        "connector_part_id_peer_report_models.py": (
            "ConnectorPartIdPeerPinCandidatePinSource",
            "ConnectorPartIdPeerPinCandidateMemberSource",
            "ConnectorPartIdPeerPinCandidateSource",
        ),
        "digital_peer_voltage_models.py": ("DigitalPeerVoltageRuleCoverage",),
        "serial_peer_reference_models.py": (
            "SerialPeerReferenceLinkCoverageEntry",
            "SerialPeerReferenceCoverageReport",
        ),
        "usb_peer_reference_models.py": (
            "UsbPeerEndpointGroupCoverage",
            "UsbPeerReferencePinCoverage",
            "UsbPeerDataShuntBranchCoverage",
            "UsbPeerDataSeriesResistorCoverage",
            "UsbPeerDataLineCoverage",
            "UsbPeerDataPathCoverage",
            "UsbPeerReferencePathCoverageEntry",
            "UsbPeerReferenceCoverageReport",
        ),
    }
)
I2C_PEER_REFERENCE_MODELS = frozenset(
    {
        "I2cPeerReferenceBusCoverage",
        "I2cPeerReferenceCoverageReport",
    }
)
PEER_COVERAGE_SERVICES = (
    "component_peer_pin_candidate_types.py",
    "component_peer_pin_coverage.py",
    "component_peer_pin_open_report_candidates.py",
    "component_peer_pin_open_report_models.py",
    "component_peer_pin_report_candidates.py",
    "component_peer_pin_source_types.py",
    "component_peer_pin_source_models.py",
    "component_peer_pin_types.py",
    "design_lint_component_peer_open_candidate_evidence.py",
    "component_named_power_input_report_models.py",
    "component_named_power_input_report_candidates.py",
    "component_named_power_input_candidates.py",
    "design_lint_component_peer_candidates.py",
    "component_power_input_peer_scan.py",
    "digital_peer_voltage_coverage.py",
    "i2c_peer_reference_coverage.py",
    "serial_peer_reference_coverage.py",
    "usb_peer_reference_coverage.py",
    "connector_footprint_peer_coverage.py",
    "connector_part_id_peer_models.py",
    "connector_part_id_peer_report_models.py",
    "connector_part_id_peer_report_sources.py",
    "connector_part_id_peer_coverage.py",
)


def test_internal_interface_coverage_services_import_theme_owners() -> None:
    expected_by_service = {
        "component_peer_pin_candidate_types.py": {
            "component_peer_pin_models": {
                "ComponentPeerPinRuleId",
                "GenericPeerPinAssignmentOutlierSource",
                "ComponentPeerUnconnectedPinSource",
            },
            "component_peer_pin_report_candidates": {
                "source_from_generic_peer_outlier",
                "source_from_unconnected_peer_evidence",
            },
            "component_peer_pin_open_report_candidates": {
                "generic_component_peer_open_source_from_candidate",
            },
            "component_peer_pin_open_report_models": {"ComponentPeerOpenReportSource"},
            "component_named_power_input_report_models": {"NamedPowerInputPeerSource"},
            "component_named_power_input_report_candidates": {
                "named_power_input_source_from_candidate",
            },
            "design_lint_component_peer_candidate_evidence": {
                "GenericPeerPinCandidate",
                "NamedPowerInputAllOpenEvidence",
                "NamedPowerInputDivergenceEvidence",
                "NamedPowerInputOpenEvidence",
                "UnconnectedPeerPinCandidate",
            },
        },
        "component_peer_pin_scan.py": {
            "component_peer_pin_source_types": {
                "PeerPinComponentIdentity",
                "PeerPinSharedAnchor",
            },
        },
        "design_lint_component_peer_open_candidate_evidence.py": {
            "component_peer_pin_types": {
                "ComponentPeerOpenRuleId",
                "GENERIC_COMPONENT_MIXED_PIN_TYPES",
                "GENERIC_COMPONENT_PIN_TYPES",
            },
        },
        "component_peer_pin_report_candidates.py": {
            "component_peer_pin_models": {
                "ComponentPeerPinAnchorSource",
                "ComponentPeerPinAssignmentSource",
                "ComponentPeerPinObservedAssignmentSource",
                "ComponentPeerUnconnectedPinSource",
                "GenericPeerPinAssignmentOutlierSource",
            },
            "component_peer_pin_source_types": {
                "PeerPinComponentIdentity",
                "PeerPinSharedAnchor",
            },
            "component_peer_pin_source_models": {"ComponentPeerPinIdentitySource"},
            "design_lint_component_peer_candidate_evidence": {
                "GenericPeerPinCandidate",
                "generic_peer_pin_assignment_outlier_candidate",
                "PeerUnconnectedPinEvidence",
                "UnconnectedPeerPinCandidate",
            },
        },
        "component_peer_pin_open_report_models.py": {
            "component_peer_pin_source_models": {"ComponentPeerPinIdentitySource"},
            "component_peer_pin_types": {
                "ComponentPeerOpenRuleId",
                "GENERIC_COMPONENT_MIXED_PIN_TYPES",
                "GENERIC_COMPONENT_PEER_OPEN_RULE_IDS",
                "GENERIC_COMPONENT_PIN_TYPES",
            },
            "connector_pin_metadata": {"pin_function_is_generic"},
            "model_primitives": {"NetName", "NonEmptyText", "Reference", "StrictModel"},
        },
        "component_peer_pin_open_report_candidates.py": {
            "component_peer_pin_open_report_models": {
                "ComponentPeerOpenAnchorSource",
                "ComponentPeerOpenAssignmentSource",
                "ComponentPeerOpenReportSource",
            },
            "component_peer_pin_scan": {"PeerPinAssignmentOutlier"},
            "component_peer_pin_source_models": {"ComponentPeerPinIdentitySource"},
            "component_peer_pin_source_types": {
                "PeerPinComponentIdentity",
                "PeerPinSharedAnchor",
            },
            "design_lint_component_peer_open_candidate_evidence": {
                "GenericComponentPeerOpenCandidate",
                "generic_component_peer_open_prompt_fields",
                "project_generic_component_peer_open_outlier",
            },
        },
        "component_peer_pin_coverage.py": {
            "component_peer_pin_candidate_types": {"ComponentPeerPinFindingCounts"},
            "component_peer_pin_models": {
                "UNCONNECTED_PEER_PIN_RULE_IDS",
                "ComponentPeerPinRuleCoverage",
            },
            "component_named_power_input_report_models": {"NAMED_POWER_INPUT_RULE_IDS"},
            "component_peer_pin_types": {"GENERIC_COMPONENT_PEER_OPEN_RULE_IDS"},
        },
        "design_lint_component_peer_candidates.py": {
            "component_peer_pin_candidate_types": {
                "ComponentPeerCandidateInputs",
                "ComponentPeerCandidateResult",
                "ComponentPeerPinFindingCounts",
            },
            "component_peer_pin_report_candidates": {
                "unconnected_peer_pin_candidate_from_evidence",
            },
            "component_named_power_input_candidates": {"named_power_input_peer_candidate"},
            "component_peer_pin_scan": {"PeerPinAssignmentOutlier"},
            "design_lint_component_peer_candidate_evidence": {
                "NamedPowerInputAllOpenEvidence",
                "NamedPowerInputDivergenceEvidence",
                "NamedPowerInputOpenEvidence",
                "PeerPinFunctionEvidence",
                "PeerUnconnectedPinEvidence",
            },
        },
        "design_lint_candidate_aggregation.py": {
            "component_peer_pin_candidate_types": {"ComponentPeerCandidateInputs"},
            "design_lint_component_peer_candidates": {"scan_component_peer_candidates"},
        },
        "design_lint_candidate_results.py": {
            "component_peer_pin_candidate_types": {"ComponentPeerPinFindingCounts"},
        },
        "connector_peer_pin_coverage.py": {
            "connector_peer_pin_models": {"ConnectorPeerPinHeuristicCoverage"},
            "connector_part_id_peer_coverage": {
                "build_connector_part_id_peer_pin_coverage",
            },
            "connector_part_id_peer_report_sources": {
                "capture_connector_part_id_peer_candidate_sources",
            },
        },
        "connector_part_id_peer_coverage.py": {
            "connector_part_id_peer_models": {"ConnectorPartIdPeerPinCoverage"},
            "connector_part_id_peer_report_models": {
                "ConnectorPartIdPeerPinCandidateSource",
            },
            "connector_peer_pin_scan": {"ConnectorPartIdPeerPinScan"},
        },
        "connector_part_id_peer_report_sources.py": {
            "connector_part_id_peer_report_models": {
                "ConnectorPartIdPeerPinCandidateMemberSource",
                "ConnectorPartIdPeerPinCandidatePinSource",
                "ConnectorPartIdPeerPinCandidateSource",
            },
            "connector_peer_pin_scan": {
                "ConnectorPartIdPeerPinCandidateSource",
                "ConnectorPartIdPeerPinScan",
                "scan_connector_part_id_peer_pins",
            },
        },
        "connector_footprint_peer_coverage.py": {
            "connector_footprint_peer_coverage_models": {"ConnectorFootprintPeerPinCoverage"},
        },
        "digital_peer_voltage_coverage.py": {
            "digital_peer_voltage_models": {"DigitalPeerVoltageRuleCoverage"},
        },
        "i2c_peer_reference_coverage.py": {
            "i2c_peer_reference_models": I2C_PEER_REFERENCE_MODELS,
        },
        "serial_peer_reference_coverage.py": {
            "serial_peer_reference_models": {
                "SerialPeerReferenceCoverageReport",
                "SerialPeerReferenceLinkCoverageEntry",
            },
        },
        "usb_peer_reference_coverage.py": {
            "usb_peer_reference_models": set(
                INTERFACE_COVERAGE_MODEL_OWNERS["usb_peer_reference_models.py"]
            ),
            "usb_peer_unsupported_models": {"UsbPeerUnsupportedMultiPinPathCoverage"},
        },
        "usb_peer_reference_models.py": {
            "usb_peer_unsupported_models": {"UsbPeerUnsupportedMultiPinPathCoverage"},
        },
        "design_lint_evaluation_types.py": {
            "component_peer_pin_models": {"ComponentPeerPinRuleCoverage"},
            "connector_peer_pin_models": {
                "ConnectorPeerPinHeuristicCoverage",
            },
            "digital_peer_voltage_models": {"DigitalPeerVoltageRuleCoverage"},
            "serial_peer_reference_models": {"SerialPeerReferenceCoverageReport"},
            "usb_peer_reference_models": {"UsbPeerReferenceCoverageReport"},
            "i2c_peer_reference_models": {"I2cPeerReferenceCoverageReport"},
            "design_lint_peer_evaluation": {
                "PeerDesignLintEvidence",
                "PeerDesignLintScanInputs",
            },
        },
        "design_lint_peer_evaluation.py": {
            "digital_peer_voltage_models": {"DigitalPeerVoltageRuleCoverage"},
            "serial_peer_reference_models": {"SerialPeerReferenceCoverageReport"},
            "usb_peer_reference_models": {"UsbPeerReferenceCoverageReport"},
            "i2c_peer_reference_models": {"I2cPeerReferenceCoverageReport"},
        },
        "design_lint_report_models.py": {
            "i2c_peer_reference_models": {"I2cPeerReferenceCoverageReport"},
        },
        "design_lint_report_peer_coverage_validation.py": {
            "component_peer_pin_models": {
                "UNCONNECTED_PEER_PIN_RULE_IDS",
                "ComponentPeerPinRuleCoverage",
            },
            "design_lint_report_component_named_power_input_validation": {
                "ComponentNamedPowerInputValidationInput",
                "validate_component_named_power_input_sources",
            },
            "design_lint_report_component_peer_open_validation": {
                "ComponentPeerOpenValidationInput",
                "validate_component_peer_open_sources",
            },
            "component_peer_pin_report_candidates": {
                "generic_peer_candidate_from_source",
                "generic_power_input_divergence_candidate_from_source",
                "unconnected_peer_pin_candidate_from_source",
            },
        },
        "design_lint_report_component_peer_open_validation.py": {
            "component_peer_pin_models": {"ComponentPeerPinRuleCoverage"},
            "component_peer_pin_open_report_candidates": {
                "generic_component_peer_open_candidate_from_source",
            },
            "component_peer_pin_types": {"GENERIC_COMPONENT_PEER_OPEN_RULE_IDS"},
            "design_lint_finding_models": {"DesignLintFinding"},
            "design_lint_report_candidate_validation": {
                "validate_report_candidate_projection",
            },
            "model_primitives": {"Digest"},
        },
        "design_lint_report_component_named_power_input_validation.py": {
            "component_named_power_input_report_candidates": {
                "named_power_input_candidate_from_source",
            },
            "component_named_power_input_report_models": {"NAMED_POWER_INPUT_RULE_IDS"},
            "component_peer_pin_models": {"ComponentPeerPinRuleCoverage"},
            "design_lint_report_candidate_validation": {"validate_report_candidate_projection"},
        },
        "component_named_power_input_report_candidates.py": {
            "component_named_power_input_candidates": {"named_power_input_peer_candidate"},
            "component_named_power_input_report_models": {
                "NamedPowerInputAssignmentSource",
                "NamedPowerInputPeerSource",
            },
            "component_peer_pin_source_models": {"ComponentPeerPinIdentitySource"},
            "design_lint_component_peer_candidate_evidence": {
                "NamedPowerInputAllOpenEvidence",
                "NamedPowerInputDivergenceEvidence",
                "NamedPowerInputOpenEvidence",
                "PeerPinFunctionEvidence",
                "PowerInputPeerCandidate",
            },
        },
        "component_named_power_input_candidates.py": {
            "design_lint_component_peer_candidate_evidence": {
                "NamedPowerInputAllOpenEvidence",
                "NamedPowerInputDivergenceEvidence",
                "NamedPowerInputOpenEvidence",
                "PowerInputPeerCandidate",
            },
        },
    }
    model_names = (
        {name for names in INTERFACE_COVERAGE_MODEL_OWNERS.values() for name in names}
        | I2C_PEER_REFERENCE_MODELS
        | {
            "ComponentPeerPinRuleId",
            "NamedPowerInputRuleId",
            "NAMED_POWER_INPUT_RULE_IDS",
            "NamedPowerInputAssignmentSource",
            "NamedPowerInputPeerSource",
            "UNCONNECTED_PEER_PIN_RULE_IDS",
            "ComponentPeerUnconnectedPinKind",
            "ComponentPeerPinObservedAssignmentSource",
            "ComponentPeerUnconnectedPinSource",
            "ComponentPeerPowerInputAssignmentSource",
            "ComponentPeerPowerInputIdentitySource",
            "GenericPowerInputDivergenceSource",
            "GenericPeerPinAssignmentOutlierSource",
            "ComponentPeerPinAssignmentSource",
            "ComponentPeerPinAnchorSource",
            "ComponentNamedPowerInputValidationInput",
            "PeerPinComponentIdentity",
            "PeerPinSharedAnchor",
            "ComponentPeerPinFindingCounts",
            "ComponentPeerOpenRuleId",
            "ComponentPeerOpenAssignmentSource",
            "ComponentPeerOpenAnchorSource",
            "ComponentPeerOpenReportSource",
            "ComponentPeerCandidateInputs",
            "ComponentPeerCandidateResult",
            "UsbPeerUnsupportedMultiPinPathCoverage",
            "ConnectorPartIdPeerPinCandidatePinSource",
            "ConnectorPartIdPeerPinCandidateMemberSource",
            "ConnectorPartIdPeerPinCandidateSource",
        }
    )
    legacy_imports: list[str] = []
    for filename, expected_imports in expected_by_service.items():
        source = HWREPO / filename
        tree = ast.parse(source.read_text(encoding="utf-8"), filename=filename)
        imported_from_owner: dict[str, set[str]] = {}
        for node in ast.walk(tree):
            if not isinstance(node, ast.ImportFrom) or node.module is None:
                continue
            owner = (
                node.module.removeprefix("kicad_tooling.hwrepo.")
                if node.level == 0 and node.module.startswith("kicad_tooling.hwrepo.")
                else node.module
            )
            if owner == "models":
                legacy_imports.extend(
                    f"{filename}:{alias.name}" for alias in node.names if alias.name in model_names
                )
            elif owner in expected_imports:
                imported_from_owner.setdefault(owner, set()).update(
                    alias.name for alias in node.names
                )
        for owner, names in expected_imports.items():
            assert names <= imported_from_owner.get(owner, set())

    for source in sorted(HWREPO.glob("*.py")):
        if source.name == "models.py":
            continue
        tree = ast.parse(source.read_text(encoding="utf-8"), filename=source.name)
        for node in ast.walk(tree):
            if isinstance(node, ast.ImportFrom) and node.level == 1 and node.module == "models":
                legacy_imports.extend(
                    f"{source.name}:{alias.name}"
                    for alias in node.names
                    if alias.name in model_names
                )

    assert not legacy_imports, (
        "Internal peer-pin services should import coverage models from their theme owners; "
        f"legacy imports: {legacy_imports}"
    )


def test_peer_coverage_adapters_stay_in_theme_owned_modules() -> None:
    module_sizes = {name: _line_count(HWREPO / name) for name in PEER_COVERAGE_SERVICES}
    oversized = {
        name: lines for name, lines in module_sizes.items() if lines >= IMPLEMENTATION_MAX_LINES
    }

    assert all((HWREPO / name).is_file() for name in PEER_COVERAGE_SERVICES)
    assert not (HWREPO / "design_lint_peer_coverage.py").exists()
    assert not oversized, f"Peer coverage must remain split by theme: {oversized}"


def test_peer_scan_contexts_enter_through_the_typed_coordinator_input() -> None:
    expected_fields = {
        "digital_peer_voltage_context",
        "serial_peer_roster",
        "rs485_peer_reference_context",
    }
    assert {item.name for item in fields(PeerDesignLintScanInputs)} == expected_fields
    assert get_type_hints(DesignLintEvaluationRequest)["peer_scan_inputs"] is (
        PeerDesignLintScanInputs
    )
    scan_inputs = get_type_hints(PeerDesignLintScanInputs)
    coordinator_inputs = get_type_hints(scan_peer_design_lint_evidence)
    assert set(scan_inputs) == expected_fields
    assert coordinator_inputs["inputs"] is PeerDesignLintScanInputs
    assert not expected_fields.intersection(coordinator_inputs)
