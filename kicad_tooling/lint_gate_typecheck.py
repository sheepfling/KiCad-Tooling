"""Derive scoped Pyright targets from active lint rule ownership."""

from __future__ import annotations

from collections.abc import Mapping
from pathlib import PurePosixPath
from types import MappingProxyType

from .hwrepo.design_lint_catalog import rule_catalog
from .hwrepo.design_lint_rule_models import DesignLintRuleMetadata
from .hwrepo.design_lint_rule_types import DesignLintTheme

RULE_GATE_TYPECHECK_PATHS = (
    "kicad_tooling/ci_typecheck.py",
    "kicad_tooling/lint_gate_typecheck.py",
    "scripts/ci.py",
    "scripts/lint_gate_scope.py",
)

_AREA_THEMES: Mapping[str, frozenset[DesignLintTheme]] = MappingProxyType(
    {
        "component_lint": frozenset({"components"}),
        "connector_lint": frozenset({"connectors"}),
        "interface_lint": frozenset({"interfaces"}),
        "power_lint": frozenset({"power"}),
        "return_path_lint": frozenset({"returns"}),
        "schematic_lint": frozenset({"schematic"}),
        "schematic_text_lint": frozenset({"schematic"}),
        "schematic_connectivity_lint": frozenset({"schematic"}),
        "schematic_hierarchy_lint": frozenset({"schematic"}),
        "pcb_lint": frozenset({"pcb"}),
        "pcb_reference_lint": frozenset({"pcb"}),
    }
)
_FULL_CATALOG_AREAS = frozenset({"design_lint", "catalog_lint"})
_PACKAGE_WIDE_AREAS = frozenset({"architecture", "evidence_lint", "parity_lint", "release_lint"})
_TRANSFORMER_WINDING_MAP_RULES = frozenset(
    {
        "component.transformer_winding_map_mismatch",
        "component.mapped_transformer_winding_groups_share_net",
    }
)
_TRANSFORMER_WINDING_MAP_SUPPORT_PATHS = (
    "kicad_tooling/ci_hosted_transformer_windings.py",
    "kicad_tooling/hwrepo/component_transformer_winding_map_models.py",
    "kicad_tooling/hwrepo/design_lint_candidate_aggregation.py",
    "kicad_tooling/hwrepo/design_lint_candidate_inputs.py",
    "kicad_tooling/hwrepo/design_lint_candidate_legacy_arguments.py",
    "kicad_tooling/hwrepo/design_lint_component_candidates.py",
    "kicad_tooling/hwrepo/design_lint_evaluation_preparation.py",
    "kicad_tooling/hwrepo/design_lint_missing_evidence.py",
    "kicad_tooling/hwrepo/design_lint_policy_models.py",
    "kicad_tooling/hwrepo/design_lint_rule_types.py",
)
_I2C_ADDRESS_REVIEW_RULES = frozenset({"bus.i2c_address_mismatch", "bus.i2c_address_collision"})
_I2C_ADDRESS_REVIEW_SUPPORT_PATHS = ("kicad_tooling/ci_hosted_i2c_address_review.py",)
_CONNECTOR_UNANCHORED_OPEN_METADATA_RULES = frozenset(
    {"connector.footprint_peer_pin_metadata_open_part_id_without_anchor"}
)
_CONNECTOR_UNANCHORED_OPEN_METADATA_SUPPORT_PATHS = (
    "kicad_tooling/ci_hosted_connector_peer_metadata_open_without_anchor_fixture_sources.py",
    "kicad_tooling/ci_hosted_connector_peer_fixture_sources.py",
    "kicad_tooling/ci_hosted_connector_return_context.py",
)
_CONNECTOR_PEER_PIN_INVENTORY_RULES = frozenset(
    {"connector.footprint_peer_pin_inventory_variance_part_id"}
)
_CONNECTOR_PEER_PIN_INVENTORY_SUPPORT_PATHS = (
    "kicad_tooling/ci_hosted_connector_peer_pin_inventory_variance_fixture_sources.py",
    "kicad_tooling/ci_hosted_connector_peer_fixture_sources.py",
    "kicad_tooling/ci_hosted_connector_return_context.py",
)
_CONNECTOR_GENERIC_POWER_PEER_OPEN_OUTLIER_RULES = frozenset(
    {
        "connector.generic_peer_power_input_open_outlier",
        "connector.generic_peer_power_output_open_outlier",
        "connector.generic_peer_power_output_open_outlier_unanchored",
    }
)
_CONNECTOR_GENERIC_POWER_PEER_ALL_OPEN_RULES = frozenset(
    {
        "connector.generic_peer_power_input_all_open",
        "connector.generic_peer_power_input_all_open_unanchored",
        "connector.generic_peer_power_output_all_open",
        "connector.generic_peer_power_output_all_open_unanchored",
    }
)
_CONNECTOR_GENERIC_POWER_PEER_ALL_OPEN_SUPPORT_PATHS = (
    "kicad_tooling/ci_hosted_connector_generic_power_input_all_open_fixture_sources.py",
    "kicad_tooling/ci_hosted_connector_generic_power_input_all_open_unanchored_fixture_sources.py",
    "kicad_tooling/ci_hosted_connector_generic_power_output_all_open_fixture_sources.py",
    "kicad_tooling/ci_hosted_connector_generic_power_output_all_open_unanchored_fixture_sources.py",
    "kicad_tooling/ci_hosted_connector_peer_fixture_sources.py",
    "kicad_tooling/ci_hosted_connector_return_context.py",
    "kicad_tooling/hwrepo/design_lint_rule_types.py",
)
_CONNECTOR_GENERIC_POWER_PEER_OPEN_OUTLIER_SUPPORT_PATHS = (
    "kicad_tooling/ci_hosted_connector_generic_power_input_open_outlier_fixture_sources.py",
    "kicad_tooling/ci_hosted_connector_generic_power_input_open_outlier_unanchored_fixture_sources.py",
    "kicad_tooling/ci_hosted_connector_generic_power_output_open_outlier_fixture_sources.py",
    "kicad_tooling/ci_hosted_connector_generic_power_output_open_outlier_unanchored_fixture_sources.py",
    "kicad_tooling/ci_hosted_connector_generic_power_peer_unanchored_open_outlier_fixture_sources.py",
    "kicad_tooling/ci_hosted_connector_peer_fixture_sources.py",
    "kicad_tooling/ci_hosted_connector_return_context.py",
    "kicad_tooling/hwrepo/design_lint_rule_types.py",
)


def _implementation_paths(rule: DesignLintRuleMetadata) -> tuple[str, ...]:
    references = (*rule.implementation_refs, rule.implementation_owner)
    paths: set[str] = set()
    owner_path: str | None = None
    for reference in references:
        module, separator, function = str(reference).partition("#")
        path = module.replace(".", "/") + ".py" if module.startswith("kicad_tooling.") else module
        parsed = PurePosixPath(path)
        if parsed.suffix != ".py" or not path.startswith("kicad_tooling/"):
            continue
        if (
            not separator
            or not function
            or parsed.is_absolute()
            or ".." in parsed.parts
            or path != parsed.as_posix()
        ):
            raise ValueError(
                f"active rule {rule.rule_id!s} has an invalid implementation reference: "
                f"{reference!r}"
            )
        paths.add(path)
        if str(reference) == rule.implementation_owner:
            owner_path = path
    if not paths or owner_path not in paths:
        raise ValueError(f"active rule {rule.rule_id!s} has no Python implementation owner")
    return tuple(sorted(paths))


def implementation_paths_by_rule() -> dict[str, tuple[str, ...]]:
    """Return sorted Python implementation targets for every active rule."""
    return {
        str(rule.rule_id): _implementation_paths(rule)
        for rule in rule_catalog(status="active").rules
    }


def typecheck_paths_for_rule(rule_id: str) -> tuple[str, ...]:
    """Return one rule's implementation modules and shared gate modules."""
    paths = implementation_paths_by_rule().get(rule_id)
    if not paths:
        raise ValueError(f"lint rule {rule_id!r} has no active catalogued implementation")
    support = (
        _TRANSFORMER_WINDING_MAP_SUPPORT_PATHS if rule_id in _TRANSFORMER_WINDING_MAP_RULES else ()
    )
    if rule_id in _CONNECTOR_UNANCHORED_OPEN_METADATA_RULES:
        support = (*support, *_CONNECTOR_UNANCHORED_OPEN_METADATA_SUPPORT_PATHS)
    if rule_id in _CONNECTOR_PEER_PIN_INVENTORY_RULES:
        support = (*support, *_CONNECTOR_PEER_PIN_INVENTORY_SUPPORT_PATHS)
    if rule_id in _CONNECTOR_GENERIC_POWER_PEER_ALL_OPEN_RULES:
        support = (*support, *_CONNECTOR_GENERIC_POWER_PEER_ALL_OPEN_SUPPORT_PATHS)
    if rule_id in _CONNECTOR_GENERIC_POWER_PEER_OPEN_OUTLIER_RULES:
        support = (*support, *_CONNECTOR_GENERIC_POWER_PEER_OPEN_OUTLIER_SUPPORT_PATHS)
    if rule_id in _I2C_ADDRESS_REVIEW_RULES:
        support = (*support, *_I2C_ADDRESS_REVIEW_SUPPORT_PATHS)
    return tuple(sorted(set(paths) | set(RULE_GATE_TYPECHECK_PATHS) | set(support)))


def typecheck_paths_for_area(area: str) -> tuple[str, ...]:
    """Return catalog-owned targets for a lint area, or empty for package-wide checks."""
    if area == "ci_lint":
        return RULE_GATE_TYPECHECK_PATHS
    if area in _PACKAGE_WIDE_AREAS:
        return ()

    catalog = rule_catalog(status="active")
    if area in _FULL_CATALOG_AREAS:
        rules = catalog.rules
    else:
        themes = _AREA_THEMES.get(area)
        if themes is None:
            raise ValueError(f"lint area {area!r} has no declared Pyright scope")
        rules = tuple(rule for rule in catalog.rules if rule.theme in themes)

    implementations = implementation_paths_by_rule()
    paths: set[str] = set(RULE_GATE_TYPECHECK_PATHS)
    for rule in rules:
        paths.update(implementations[str(rule.rule_id)])
    return tuple(sorted(paths))
