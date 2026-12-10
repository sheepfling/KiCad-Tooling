"""Keep connector peer source models in focused owners and direct imports."""

from __future__ import annotations

import ast
from types import MappingProxyType

import pytest

from kicad_tooling.hwrepo import (
    connector_footprint_peer_coverage_models,
    connector_peer_pin_assignment_outlier_source_models,
    connector_peer_pin_generic_all_open_source_models,
    connector_peer_pin_numeric_open_source_models,
    connector_peer_pin_passive_return_source_models,
    connector_peer_pin_report_source_models,
    connector_peer_pin_report_source_primitives,
)
from kicad_tooling.hwrepo import models as compatibility_models
from tests.lint_architecture_support import (
    HWREPO,
    IMPLEMENTATION_MAX_LINES,
    line_count,
    top_level_definitions,
)

pytestmark = [
    pytest.mark.design_lint,
    pytest.mark.connector_lint,
    pytest.mark.evidence_lint,
    pytest.mark.architecture,
]

SOURCE_MODEL_OWNERS = MappingProxyType(
    {
        "connector_peer_pin_generic_all_open_source_models.py": (
            connector_peer_pin_generic_all_open_source_models,
            (
                "ConnectorGenericPeerAllOpenCandidateSource",
                "ConnectorGenericPeerOpenPinSource",
                "ConnectorGenericPeerSharedAnchorSource",
            ),
        ),
        "connector_peer_pin_passive_return_source_models.py": (
            connector_peer_pin_passive_return_source_models,
            (
                "ConnectorFootprintPassiveReturnCandidateSource",
                "ConnectorFootprintPassiveReturnPeerSource",
            ),
        ),
        "connector_peer_pin_assignment_outlier_source_models.py": (
            connector_peer_pin_assignment_outlier_source_models,
            (
                "ConnectorPeerPinAssignmentEvidenceRow",
                "ConnectorPeerPinAssignmentOutlierCandidateSource",
            ),
        ),
        "connector_peer_pin_numeric_open_source_models.py": (
            connector_peer_pin_numeric_open_source_models,
            (
                "ConnectorNumericPeerOpenPinSource",
                "ConnectorNumericPeerOpenAnchorSource",
                "ConnectorNumericPeerOpenNoConnectMarkerSource",
                "ConnectorNumericPeerOpenCandidateSource",
            ),
        ),
    }
)
SOURCE_TYPE_ALIASES = (
    "ConnectorPeerPinIdentityBasis",
    "ConnectorGenericPeerPinElectricalType",
    "ConnectorReviewedPinRole",
)
SOURCE_MODEL_OWNER_BY_NAME = {
    model_name: filename.removesuffix(".py")
    for filename, (_, model_names) in SOURCE_MODEL_OWNERS.items()
    for model_name in model_names
}
SOURCE_TYPE_OWNER_BY_NAME = {
    name: "connector_peer_pin_report_source_primitives" for name in SOURCE_TYPE_ALIASES
}


def test_connector_peer_source_models_stay_in_theme_owners() -> None:
    facade_path = HWREPO / "connector_peer_pin_report_source_models.py"
    primitives_path = HWREPO / "connector_peer_pin_report_source_primitives.py"
    registry_definitions = top_level_definitions(HWREPO / "models.py")

    assert line_count(facade_path) < IMPLEMENTATION_MAX_LINES
    assert top_level_definitions(facade_path) == {"__all__"}
    assert line_count(primitives_path) < IMPLEMENTATION_MAX_LINES

    for filename, (owner_module, model_names) in SOURCE_MODEL_OWNERS.items():
        owner_path = HWREPO / filename
        assert line_count(owner_path) < IMPLEMENTATION_MAX_LINES
        assert set(model_names) <= top_level_definitions(owner_path)
        assert all(
            getattr(owner_module, name).__module__ == owner_module.__name__ for name in model_names
        )
        assert all(hasattr(connector_peer_pin_report_source_models, name) for name in model_names)
        assert all(
            getattr(connector_peer_pin_report_source_models, name) is getattr(owner_module, name)
            for name in model_names
        )
        assert not (set(model_names) & registry_definitions)
        assert all(not hasattr(compatibility_models, name) for name in model_names)

    assert set(SOURCE_TYPE_ALIASES) <= top_level_definitions(primitives_path)
    assert all(
        getattr(connector_peer_pin_report_source_primitives, name)
        is getattr(connector_peer_pin_report_source_models, name)
        for name in SOURCE_TYPE_ALIASES
    )
    assert all(not hasattr(compatibility_models, name) for name in SOURCE_TYPE_ALIASES)


def test_connector_peer_source_consumers_import_theme_owners_directly() -> None:
    owner_by_name = SOURCE_MODEL_OWNER_BY_NAME | SOURCE_TYPE_OWNER_BY_NAME
    for source_path in HWREPO.glob("*.py"):
        if source_path.name == "connector_peer_pin_report_source_models.py":
            continue
        tree = ast.parse(source_path.read_text(encoding="utf-8"), filename=source_path.name)
        for node in ast.walk(tree):
            if isinstance(node, ast.ImportFrom):
                assert node.module != "connector_peer_pin_report_source_models", source_path.name
                assert not (
                    node.module is None
                    and any(
                        alias.name == "connector_peer_pin_report_source_models"
                        for alias in node.names
                    )
                ), source_path.name
                for alias in node.names:
                    owner = owner_by_name.get(alias.name)
                    if owner is not None:
                        assert node.module == owner, (source_path.name, alias.name, node.module)
            elif isinstance(node, ast.Import):
                assert not any(
                    alias.name.endswith(".connector_peer_pin_report_source_models")
                    for alias in node.names
                ), source_path.name


def test_connector_footprint_peer_candidate_sources_stay_out_of_compatibility_registry() -> None:
    owner_path = HWREPO / "connector_footprint_peer_coverage_models.py"
    model_names = (
        "ConnectorFootprintPeerAssignmentSource",
        "ConnectorFootprintPeerPinCandidateSource",
    )

    assert line_count(owner_path) < IMPLEMENTATION_MAX_LINES
    assert set(model_names) <= top_level_definitions(owner_path)
    assert all(
        getattr(connector_footprint_peer_coverage_models, name).__module__
        == connector_footprint_peer_coverage_models.__name__
        for name in model_names
    )
    assert not (set(model_names) & top_level_definitions(HWREPO / "models.py"))
    assert all(not hasattr(compatibility_models, name) for name in model_names)
